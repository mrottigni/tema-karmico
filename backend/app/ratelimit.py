"""Limitatore di richieste a finestra scorrevole, in memoria.

Gli IP restano in memoria solo finché servono: al più circa due minuti dopo l'ultima richiesta
(l'informativa privacy lo promette).
"""
from collections import deque


class RateLimiter:
    def __init__(self, per_minute: int = 30):
        self.per_minute = per_minute
        self._hits: dict[str, deque[float]] = {}
        self._ultima_pulizia: float | None = None

    def pulisci(self, now: float) -> None:
        for k in [k for k, v in self._hits.items() if not v or v[-1] <= now - 60]:
            del self._hits[k]
        self._ultima_pulizia = now

    def allow(self, key: str, now: float) -> bool:
        if self._ultima_pulizia is None or now - self._ultima_pulizia >= 60:
            self.pulisci(now)
        hits = self._hits.setdefault(key, deque())
        while hits and hits[0] <= now - 60:
            hits.popleft()
        if len(hits) >= self.per_minute:
            return False
        hits.append(now)
        return True

    def ip_in_memoria(self) -> int:
        return len(self._hits)
