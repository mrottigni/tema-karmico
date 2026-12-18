"""Costruisce il database SQLite delle città da file GeoNames.

Uso:
    python backend/scripts/build_cities.py <cities1000.txt> <admin1CodesASCII.txt> <out.sqlite> [alt_it.txt [admin2Codes.txt]]
"""
import csv
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.places import normalize  # noqa: E402

csv.field_size_limit(sys.maxsize)

SCHEMA = """
CREATE TABLE cities(
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, region TEXT NOT NULL, province TEXT NOT NULL, country TEXT NOT NULL,
    lat REAL NOT NULL, lon REAL NOT NULL, tz TEXT NOT NULL, population INTEGER NOT NULL);
-- is_display = 1: il nome normalizzato è quello mostrato; 0: solo nome alternativo
CREATE TABLE names(city_id INTEGER NOT NULL, norm TEXT NOT NULL, is_display INTEGER NOT NULL,
    prio INTEGER NOT NULL);  -- popolazione, +10^10 per l'Italia: ordina a parità di match
"""


def _read_admin(path: Path) -> dict[str, tuple[str, int]]:
    """Chiave admin -> (nome, geonameid)."""
    out = {}
    with open(path, encoding="utf-8", newline="") as f:
        for row in csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            if len(row) >= 4:
                out[row[0]] = (row[1], int(row[3]))
    return out


def _read_italian_names(path: Path) -> dict[int, str]:
    """Nome italiano per geonameid: preferito, altrimenti il primo; esclusi colloquiali e storici."""
    chosen: dict[int, tuple[bool, str]] = {}
    with open(path, encoding="utf-8", newline="") as f:
        for row in csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            if len(row) < 8 or row[2] != "it" or row[6] == "1" or row[7] == "1" or not row[3]:
                continue
            gid, preferred = int(row[1]), row[4] == "1"
            if gid not in chosen or (preferred and not chosen[gid][0]):
                chosen[gid] = (preferred, row[3])
    return {gid: name for gid, (_, name) in chosen.items()}


def _localized(entry: tuple[str, int] | None, italian: dict[int, str]) -> str:
    if entry is None:
        return ""
    return italian.get(entry[1], entry[0])


def build(cities_txt: Path, admin1_txt: Path, out_db: Path, alt_it_txt: Path | None = None,
          admin2_txt: Path | None = None) -> int:
    admin1 = _read_admin(admin1_txt)
    admin2 = _read_admin(admin2_txt) if admin2_txt else {}
    italian = _read_italian_names(alt_it_txt) if alt_it_txt else {}
    out_db = Path(out_db)
    out_db.parent.mkdir(parents=True, exist_ok=True)
    out_db.unlink(missing_ok=True)
    db = sqlite3.connect(out_db)
    db.executescript(SCHEMA)
    count = 0
    with open(cities_txt, encoding="utf-8", newline="") as f:
        for r in csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            if len(r) < 18:
                continue
            gid, name, ascii_name, alts = int(r[0]), r[1], r[2], r[3]
            country = r[8]
            region = _localized(admin1.get(f"{country}.{r[10]}"), italian)
            province = _localized(admin2.get(f"{country}.{r[10]}.{r[11]}"), italian)
            display = italian.get(gid, name)
            db.execute(
                "INSERT INTO cities VALUES (?,?,?,?,?,?,?,?,?)",
                (gid, display, region, province, country, float(r[4]), float(r[5]), r[17], int(r[14] or 0)),
            )
            shown = normalize(display)
            norms = {normalize(n) for n in [name, ascii_name, *alts.split(",")] if n} - {shown, ""}
            prio = int(r[14] or 0) + (10**10 if country == "IT" else 0)
            rows = [(gid, n, 0, prio) for n in norms]
            if shown:
                rows.append((gid, shown, 1, prio))
            db.executemany("INSERT INTO names VALUES (?,?,?,?)", rows)
            count += 1
    db.execute("CREATE INDEX names_norm ON names(is_display, norm, prio, city_id)")
    db.commit()
    db.close()
    return count


if __name__ == "__main__":
    if len(sys.argv) not in (4, 5, 6):
        sys.exit(__doc__)
    alt = Path(sys.argv[4]) if len(sys.argv) >= 5 else None
    adm2 = Path(sys.argv[5]) if len(sys.argv) == 6 else None
    n = build(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), alt, adm2)
    print(f"{n} città scritte in {sys.argv[3]}")
