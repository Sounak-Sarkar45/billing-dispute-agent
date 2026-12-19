"""Credentials for the browser front ends.

Console (tenant support staff)
  Email + password. Passwords are stored as scrypt hashes (n=2^15, r=8, p=1, 16-byte salt). A successful login
  sets an HttpOnly, Secure, SameSite=Strict cookie holding a session token signed by the server (HMAC-SHA256,
  8-hour expiry). The tenant and role in the token come from the user record, never from the browser.

Widget (the tenant's end customer, inside the tenant's own app)
  The tenant's backend signs a short-lived token with its Ed25519 private key; this service stores only the
  public key. The token names the customer, so a customer can see and dispute only their own invoices.
  Format: base64url(json payload) "." base64url(signature); payload {"kid", "sub" (customer id), "iat", "exp"}.
  Lifetime at most 15 minutes.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

SESSION_TTL_S = 8 * 3600
WIDGET_MAX_TTL_S = 15 * 60
_SCRYPT = {"n": 2 ** 15, "r": 8, "p": 1, "maxmem": 64 * 1024 * 1024, "dklen": 32}


def _b64e(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _b64d(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


# ---------------------------------------------------------------- passwords
def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(password.encode(), salt=salt, **_SCRYPT)
    return f"scrypt$15$8$1${_b64e(salt)}${_b64e(dk)}"


def check_password(password: str, stored: str | None) -> bool:
    if not stored:
        hashlib.scrypt(b"x", salt=b"0" * 16, **_SCRYPT)     # same work for unknown users: no timing oracle
        return False
    try:
        _, n, r, p, salt, dk = stored.split("$")
        got = hashlib.scrypt(password.encode(), salt=_b64d(salt), n=2 ** int(n), r=int(r), p=int(p),
                             maxmem=_SCRYPT["maxmem"], dklen=len(_b64d(dk)))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(got, _b64d(dk))


# ---------------------------------------------------------------- console sessions
def issue_session(server_secret: str, tenant: str, role: str, email: str, name: str, now: int | None = None) -> str:
    now = int(time.time()) if now is None else now
    body = _b64e(json.dumps({"t": tenant, "r": role, "e": email, "n": name, "exp": now + SESSION_TTL_S},
                            separators=(",", ":")).encode())
    mac = _b64e(hmac.new(server_secret.encode(), body.encode(), hashlib.sha256).digest())
    return f"{body}.{mac}"


def read_session(server_secret: str, token: str | None, now: int | None = None) -> dict | None:
    if not token or token.count(".") != 1:
        return None
    body, mac = token.split(".")
    want = _b64e(hmac.new(server_secret.encode(), body.encode(), hashlib.sha256).digest())
    if not hmac.compare_digest(want, mac):
        return None
    try:
        data = json.loads(_b64d(body))
    except ValueError:
        return None
    if data.get("exp", 0) < (int(time.time()) if now is None else now):
        return None
    return data


# ---------------------------------------------------------------- widget tokens
def new_widget_keypair() -> tuple[str, str]:
    """(private key for the tenant to keep, public key for this service), both base64."""
    k = Ed25519PrivateKey.generate()
    from cryptography.hazmat.primitives import serialization as s
    priv = k.private_bytes(s.Encoding.Raw, s.PrivateFormat.Raw, s.NoEncryption())
    pub = k.public_key().public_bytes(s.Encoding.Raw, s.PublicFormat.Raw)
    return base64.b64encode(priv).decode(), base64.b64encode(pub).decode()


def sign_widget_token(private_key_b64: str, key_id: str, customer_id: str, ttl_s: int = 600,
                      now: int | None = None) -> str:
    """What the tenant's own backend runs (reference implementation)."""
    now = int(time.time()) if now is None else now
    payload = _b64e(json.dumps({"kid": key_id, "sub": customer_id, "iat": now, "exp": now + ttl_s},
                               separators=(",", ":")).encode())
    sig = Ed25519PrivateKey.from_private_bytes(base64.b64decode(private_key_b64)).sign(payload.encode())
    return f"{payload}.{_b64e(sig)}"


def widget_key_id(token: str) -> str | None:
    try:
        return json.loads(_b64d(token.split(".")[0])).get("kid")
    except (ValueError, IndexError, AttributeError):
        return None


def verify_widget_token(public_key_b64: str, token: str, now: int | None = None) -> dict | None:
    try:
        payload, sig = token.split(".")
        Ed25519PublicKey.from_public_bytes(base64.b64decode(public_key_b64)).verify(_b64d(sig), payload.encode())
        data = json.loads(_b64d(payload))
    except (ValueError, InvalidSignature, TypeError):
        return None
    now = int(time.time()) if now is None else now
    if not isinstance(data.get("sub"), str) or not data["sub"]:
        return None
    if data.get("exp", 0) < now or data.get("iat", 0) > now + 60 or data["exp"] - data.get("iat", 0) > WIDGET_MAX_TTL_S:
        return None
    return data
