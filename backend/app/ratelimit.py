"""Limitatore di richieste a finestra scorrevole, in memoria."""
from collections import deque


class RateLimiter:
    def __init__(self, per_minute: int = 30):
        self.per_minute = per_minute
        self._hits: dict[str, deque[float]] = {}

    def allow(self, key: str, now: float) -> bool:
        hits = self._hits.setdefault(key, deque())
        while hits and hits[0] <= now - 60:
            hits.popleft()
        if len(hits) >= self.per_minute:
            return False
        hits.append(now)
        if len(self._hits) > 10_000:  # evita crescita illimitata della memoria
            for k in [k for k, v in self._hits.items() if not v or v[-1] <= now - 60]:
                del self._hits[k]
        return True
