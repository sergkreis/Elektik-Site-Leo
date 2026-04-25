"""Tiny in-process rate limiter — good enough for a single-instance backend.

We keep a mapping of {client_ip: deque[timestamps]} and drop entries older than
the window. No external dependency, no Redis, no race conditions worth worrying
about at this traffic profile.
"""

from __future__ import annotations

import time
from collections import defaultdict, deque
from threading import Lock


class RateLimiter:
    def __init__(self, max_events: int, window_seconds: int) -> None:
        self.max_events = max_events
        self.window = window_seconds
        self._events: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def allow(self, key: str) -> bool:
        """Return True and record the event, or False if the caller is over limit."""
        now = time.monotonic()
        cutoff = now - self.window
        with self._lock:
            q = self._events[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= self.max_events:
                return False
            q.append(now)
            return True

    def gc(self, max_keys: int = 10_000) -> None:
        """Opportunistic cleanup. Call occasionally if you're worried about memory."""
        if len(self._events) <= max_keys:
            return
        now = time.monotonic()
        cutoff = now - self.window
        with self._lock:
            stale = [k for k, q in self._events.items() if not q or q[-1] < cutoff]
            for k in stale:
                del self._events[k]
