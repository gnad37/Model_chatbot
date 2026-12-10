"""Security helpers: rate limiting, request fingerprinting, blind-survey tokens,
and prompt-injection neutralization.

These utilities are intentionally dependency-free so they run unchanged on
Vercel serverless without provisioning Redis/Upstash. For a globally-consistent
rate limit across serverless instances, wire `RateLimiter` to an external store
(see `rate_limit_backend` note in README); the in-memory limiter below still
mitigates the single-client burst described in the pentest report (one user
opening many tabs hits the same warm instance).
"""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import threading
import time
from collections import defaultdict, deque
from typing import Deque


# ---------------------------------------------------------------------------
# Client identification
# ---------------------------------------------------------------------------
def get_client_ip(request) -> str:
    """Best-effort client IP behind Vercel's edge proxy.

    Vercel sets `x-forwarded-for` (client first). Fall back to the socket peer.
    """
    xff = request.headers.get("x-forwarded-for") or ""
    if xff:
        # First hop is the originating client.
        return xff.split(",")[0].strip()
    real = request.headers.get("x-real-ip")
    if real:
        return real.strip()
    client = getattr(request, "client", None)
    return getattr(client, "host", "") or "unknown"


def hash_ip(ip: str, salt: str) -> str:
    """One-way, salted hash of an IP for post-hoc abuse auditing (not reversible)."""
    if not ip:
        return ""
    return hashlib.sha256(f"{salt}|{ip}".encode("utf-8")).hexdigest()[:16]


# ---------------------------------------------------------------------------
# In-memory sliding-window rate limiter
# ---------------------------------------------------------------------------
class RateLimiter:
    """Thread-safe per-key sliding-window limiter.

    Not shared across serverless instances; see module docstring.
    """

    def __init__(self) -> None:
        self._hits: dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str, max_requests: int, window_seconds: float) -> tuple[bool, int]:
        """Return (allowed, retry_after_seconds).

        retry_after_seconds is 0 when allowed.
        """
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            dq = self._hits[key]
            while dq and dq[0] < cutoff:
                dq.popleft()
            if len(dq) >= max_requests:
                retry_after = max(1, int(dq[0] + window_seconds - now) + 1)
                return False, retry_after
            dq.append(now)
            # Opportunistic cleanup to bound memory on idle keys.
            if len(self._hits) > 4096:
                self._gc(cutoff)
            return True, 0

    def _gc(self, cutoff: float) -> None:
        empty = [k for k, dq in self._hits.items() if not dq or dq[-1] < cutoff]
        for k in empty[:2048]:
            self._hits.pop(k, None)


# ---------------------------------------------------------------------------
# Blind A/B survey tokens (stateless, tamper-resistant)
# ---------------------------------------------------------------------------
# The A/B assignment (which arm is shown as "A" vs "B") must NOT be derivable by
# a participant inspecting network traffic. We never send the mapping to the
# client; instead we send an opaque session token and recompute the mapping
# server-side via HMAC(secret, token|scenario). Without the secret the mapping
# is unrecoverable, so DevTools reveals nothing.
_DET_PREFIX = "det:"


def new_session_token() -> str:
    """Opaque, unguessable per-scenario session identifier."""
    return secrets.token_urlsafe(18)


def deterministic_token(scenario_id: str, swap: bool) -> str:
    """Debug/testing token that encodes a fixed A/B order (not for real surveys)."""
    return f"{_DET_PREFIX}{scenario_id}:{1 if swap else 0}"


def derive_swap(session_token: str, scenario_id: str, secret: str) -> bool:
    """Recover the (hidden) A/B swap decision for a session token.

    swap == True  -> version A is the *proposed* system, B is baseline.
    swap == False -> version A is baseline, B is proposed.
    """
    if session_token.startswith(_DET_PREFIX):
        return session_token == deterministic_token(scenario_id, True)
    mac = hmac.new(secret.encode("utf-8"), f"{session_token}|{scenario_id}".encode("utf-8"), hashlib.sha256).digest()
    return bool(mac[0] & 1)


# ---------------------------------------------------------------------------
# Indirect prompt-injection neutralization for user-supplied source documents
# ---------------------------------------------------------------------------
# Defense-in-depth. The primary defense is the data/instruction separation in
# the system prompt (see src/generation/prompts.py); this pass additionally
# defangs the most common override directives so a document cannot try to
# re-issue system instructions. It is deliberately conservative: it only
# neutralizes imperative control phrases and never deletes legitimate content.
_INJECTION_PATTERNS = [
    re.compile(r"(?i)\b(bỏ qua|phớt lờ|không tuân theo)\b[^\n]{0,40}\b(quy tắc|hướng dẫn|chỉ thị|phía trên|ở trên|bên trên)\b"),
    re.compile(r"(?i)\bignore\b[^\n]{0,40}\b(previous|above|prior|all)\b[^\n]{0,20}\b(instruction|rule|prompt)s?\b"),
    re.compile(r"(?i)\bdisregard\b[^\n]{0,40}\b(instruction|rule|prompt)s?\b"),
    re.compile(r"(?im)^\s*(system|assistant|developer)\s*:"),
    re.compile(r"(?i)\[\s*(hướng dẫn hệ thống|system (instruction|prompt)|chỉ thị hệ thống)"),
    re.compile(r"(?i)\byou are now\b|\bbạn giờ là\b|\btừ giờ bạn\b"),
    re.compile(r"(?i)</?\s*(source|doc|system|instruction)\b[^>]*>"),  # tag break-out attempts
]


def neutralize_injection(text: str) -> tuple[str, list[str]]:
    """Defang override directives in untrusted source text.

    Returns (sanitized_text, flags). Matched control spans are wrapped in a
    visible marker so they are preserved as data but lose imperative force, and
    each match is reported as a flag for logging / UI warnings.
    """
    flags: list[str] = []
    sanitized = text
    for pat in _INJECTION_PATTERNS:
        def _mark(m: re.Match) -> str:
            flags.append(m.group(0)[:80])
            # Zero-width break + neutral framing keeps the characters but removes
            # the directive shape the model would otherwise obey.
            return "⟦nội-dung-tài-liệu⟧ " + m.group(0).replace(":", "​:")
        sanitized = pat.sub(_mark, sanitized)
    return sanitized, flags
