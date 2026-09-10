"""Session-bound, expiring in-memory Agent attachments."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import secrets
import threading
import time

from .security import Session

CONTEXT_TTL = 24 * 60 * 60
MAX_CONTEXT_CHARS = 1_500_000


@dataclass
class _Context:
    owner: str
    markdown: str
    label: str
    expires_at: float


class ContextStore:
    """Short-lived detailed reports bound to one authenticated session."""

    def __init__(self, *, ttl: int = CONTEXT_TTL, max_entries: int = 8) -> None:
        self.ttl = ttl
        self.max_entries = max_entries
        self._items: dict[str, _Context] = {}
        self._lock = threading.RLock()

    @staticmethod
    def _owner(session: Session) -> str:
        return hashlib.sha256(session.token.encode("utf-8")).hexdigest()

    def put(self, session: Session, markdown: str, label: str) -> tuple[str, _Context]:
        now = time.time()
        with self._lock:
            self.purge(now)
            owner = self._owner(session)
            # A session has one active attachment. Replacing it eagerly keeps
            # stale context IDs from remaining usable for the full fallback TTL.
            for key in [key for key, item in self._items.items() if item.owner == owner]:
                self._items.pop(key, None)
            while len(self._items) >= self.max_entries:
                oldest = min(self._items, key=lambda key: self._items[key].expires_at)
                self._items.pop(oldest, None)
            context_id = secrets.token_urlsafe(24)
            value = _Context(
                owner=owner,
                markdown=markdown[:MAX_CONTEXT_CHARS],
                label=label[:160],
                expires_at=now + self.ttl,
            )
            self._items[context_id] = value
            return context_id, value

    def get(self, session: Session, context_id: object) -> _Context | None:
        if not isinstance(context_id, str) or not context_id:
            return None
        now = time.time()
        with self._lock:
            self.purge(now)
            value = self._items.get(context_id)
            if value is None or value.owner != self._owner(session):
                return None
            return value

    def remove_owner(self, session: Session) -> int:
        owner = self._owner(session)
        with self._lock:
            keys = [key for key, value in self._items.items() if value.owner == owner]
            for key in keys:
                self._items.pop(key, None)
            return len(keys)

    def purge(self, now: float | None = None) -> None:
        current = time.time() if now is None else now
        with self._lock:
            for key in [key for key, value in self._items.items() if value.expires_at <= current]:
                self._items.pop(key, None)


