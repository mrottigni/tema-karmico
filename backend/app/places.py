"""Ricerca città su database SQLite costruito da GeoNames."""
import re
import sqlite3
import threading
import unicodedata
from dataclasses import dataclass
from pathlib import Path

# Lettere che NFKD non scompone in base + segno diacritico.
_FOLD = str.maketrans({"ø": "o", "đ": "d", "ł": "l", "ß": "ss", "æ": "ae", "œ": "oe", "ð": "d", "þ": "th", "ı": "i"})


@dataclass(frozen=True)
class City:
    id: int
    name: str
    region: str
    province: str
    country: str
    lat: float
    lon: float
    tz: str


def normalize(s: str) -> str:
    """Minuscole, senza accenti; apostrofi e trattini diventano spazi."""
    s = s.lower().translate(_FOLD)
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = re.sub(r"['’`´\-‐–]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


class Places:
    def __init__(self, db_path: Path):
        if not Path(db_path).is_file():
            raise FileNotFoundError(f"Database delle città non trovato: {db_path}")
        uri = Path(db_path).resolve().as_uri() + "?mode=ro"
        self._uri = uri
        self._local = threading.local()

    @property
    def _db(self) -> sqlite3.Connection:
        """Connessione di sola lettura per thread (sqlite3 non è sicuro in concorrenza)."""
        db = getattr(self._local, "db", None)
        if db is None:
            db = self._local.db = sqlite3.connect(self._uri, uri=True)
        return db

    def search(self, q: str, limit: int = 10) -> list[City]:
        q = normalize(q).encode("utf-8", "ignore").decode("utf-8")  # scarta surrogati isolati
        if len(q) < 2:
            return []
        # Ricerca per prefisso con range scan sull'indice coprente names(is_display, norm, prio, city_id).
        # Ordine: prima l'Italia, poi il resto; in ciascun gruppo: nome mostrato esatto, alias esatto,
        # nome mostrato per prefisso, alias per prefisso; a parità popolazione decrescente.
        # prio = popolazione (+10^10 per l'Italia). Si passa al livello successivo solo se manca spazio.
        hi = q + "\uffff"
        italy = 10**10
        ids: list[int] = []
        have: set[int] = set()
        for in_italy in (True, False):
            pc = "prio >= ?" if in_italy else "prio < ?"
            for display, rng, args in (
                (1, "norm = ?", (q,)),
                (0, "norm = ?", (q,)),
                (1, "norm > ? AND norm < ?", (q, hi)),
                (0, "norm > ? AND norm < ?", (q, hi)),
            ):
                if len(ids) >= limit:
                    break
                for (cid,) in self._db.execute(
                    f"SELECT city_id FROM names WHERE is_display = ? AND {rng} AND {pc} "
                    "GROUP BY city_id ORDER BY MAX(prio) DESC, city_id LIMIT ?",
                    (display, *args, italy, limit + len(have)),
                ):
                    if cid not in have and len(ids) < limit:
                        ids.append(cid)
                        have.add(cid)
        if not ids:
            return []
        marks = ",".join("?" * len(ids))
        by_id = {r[0]: City(*r) for r in self._db.execute(
            f"SELECT id, name, region, province, country, lat, lon, tz FROM cities WHERE id IN ({marks})", ids)}
        return [by_id[i] for i in ids]

    def get(self, city_id: int) -> City | None:
        row = self._db.execute(
            "SELECT id, name, region, province, country, lat, lon, tz FROM cities WHERE id = ?",
            (city_id,),
        ).fetchone()
        return City(*row) if row else None
