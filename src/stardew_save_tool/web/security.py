"""Framework-independent authentication helpers for the hidden agent UI."""

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass, field
import hashlib
import os
import secrets
import threading
import time
from typing import Deque


AGENT_ACCESS_KEY_ENV = "STARDEW_AGENT_ACCESS_KEY"
DEFAULT_AGENT_ACCESS_KEY = "admin"
DEFAULT_SESSION_TTL = 24 * 60 * 60


class AuthenticationError(Exception):
    """The supplied access key or session is invalid."""


class RateLimitError(AuthenticationError):
    """Too many failed login attempts were made for one address."""

    def __init__(self, retry_after: int) -> None:
        super().__init__("尝试次数过多，请稍后重试")
        self.retry_after = max(1, int(retry_after))


@dataclass(frozen=True)
class Session:
    token: str = field(repr=False)
    csrf_token: str = field(repr=False)
    created_at: float
    expires_at: float

    def public_dict(self) -> dict[str, object]:
        return {
            "authenticated": True,
            "csrf_token": self.csrf_token,
            "expires_at": self.expires_at,
        }


def check_access_key(candidate: object) -> bool:
    """Compare against the current server-side Agent access key."""

    if not isinstance(candidate, str):
        candidate = ""
    configured = os.environ.get(AGENT_ACCESS_KEY_ENV) or DEFAULT_AGENT_ACCESS_KEY
    return secrets.compare_digest(
        candidate.encode("utf-8", "surrogatepass"),
        configured.encode("utf-8", "surrogatepass"),
    )


def _token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8", "surrogatepass")).hexdigest()


class SessionStore:
    """In-memory sessions plus a small per-IP failed-login limiter."""

    def __init__(
        self,
        *,
        session_ttl: int = DEFAULT_SESSION_TTL,
        max_failures: int = 5,
        failure_window: int = 15 * 60,
        block_for: int = 15 * 60,
    ) -> None:
        if session_ttl <= 0 or max_failures <= 0 or failure_window <= 0 or block_for <= 0:
            raise ValueError("Session 与限速参数必须大于零")
        self.session_ttl = session_ttl
        self.max_failures = max_failures
        self.failure_window = failure_window
        self.block_for = block_for
        self._sessions: dict[str, Session] = {}
        self._failures: dict[str, Deque[float]] = defaultdict(deque)
        self._blocked_until: dict[str, float] = {}
        self._lock = threading.RLock()

    @staticmethod
    def _address(value: object) -> str:
        address = str(value or "unknown").strip()
        return address[:128] or "unknown"

    def _prune_failures(self, address: str, now: float) -> Deque[float]:
        failures = self._failures[address]
        cutoff = now - self.failure_window
        while failures and failures[0] <= cutoff:
            failures.popleft()
        if not failures:
            self._failures.pop(address, None)
            return deque()
        return failures

    def _check_rate_limit(self, address: str, now: float) -> None:
        blocked_until = self._blocked_until.get(address, 0.0)
        if blocked_until > now:
            raise RateLimitError(int(blocked_until - now + 0.999))
        if blocked_until:
            self._blocked_until.pop(address, None)
            self._failures.pop(address, None)

    def login(self, access_key: object, ip_address: object, *, now: float | None = None) -> Session:
        current = time.time() if now is None else float(now)
        address = self._address(ip_address)
        with self._lock:
            self._check_rate_limit(address, current)
            if not check_access_key(access_key):
                failures = self._prune_failures(address, current)
                failures.append(current)
                self._failures[address] = failures
                if len(failures) >= self.max_failures:
                    self._blocked_until[address] = current + self.block_for
                    raise RateLimitError(self.block_for)
                raise AuthenticationError("密钥错误")

            self._failures.pop(address, None)
            self._blocked_until.pop(address, None)
            token = secrets.token_urlsafe(32)
            session = Session(
                token=token,
                csrf_token=secrets.token_urlsafe(32),
                created_at=current,
                expires_at=current + self.session_ttl,
            )
            self._sessions[_token_digest(token)] = session
            self.purge(now=current)
            return session

    def get(self, token: object, *, now: float | None = None) -> Session | None:
        if not isinstance(token, str) or not token:
            return None
        current = time.time() if now is None else float(now)
        digest = _token_digest(token)
        with self._lock:
            session = self._sessions.get(digest)
            if session is None:
                return None
            if session.expires_at <= current:
                self._sessions.pop(digest, None)
                return None
            return session

    def validate(
        self,
        token: object,
        *,
        csrf_token: object | None = None,
        require_csrf: bool = False,
        now: float | None = None,
    ) -> Session | None:
        session = self.get(token, now=now)
        if session is None:
            return None
        if require_csrf:
            candidate = csrf_token if isinstance(csrf_token, str) else ""
            if not secrets.compare_digest(candidate, session.csrf_token):
                return None
        return session

    def logout(self, token: object) -> bool:
        if not isinstance(token, str) or not token:
            return False
        with self._lock:
            return self._sessions.pop(_token_digest(token), None) is not None

    def purge(self, *, now: float | None = None) -> None:
        current = time.time() if now is None else float(now)
        with self._lock:
            expired = [key for key, value in self._sessions.items() if value.expires_at <= current]
            for key in expired:
                self._sessions.pop(key, None)
            for address in list(self._failures):
                self._prune_failures(address, current)
            for address, blocked_until in list(self._blocked_until.items()):
                if blocked_until <= current:
                    self._blocked_until.pop(address, None)


__all__ = [
    "AGENT_ACCESS_KEY_ENV",
    "AuthenticationError",
    "DEFAULT_AGENT_ACCESS_KEY",
    "DEFAULT_SESSION_TTL",
    "RateLimitError",
    "Session",
    "SessionStore",
    "check_access_key",
]
