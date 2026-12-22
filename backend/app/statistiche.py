"""Contatore anonimo delle visite: solo totali giornalieri, mai righe per singola visita.

Si salvano le aperture di ogni pagina, i temi calcolati e il nome dei siti di provenienza. Non si salvano IP,
tipo di browser, orari o dati di nascita, quindi si contano le aperture e non le persone.

Per leggere i totali degli ultimi 30 giorni:  python backend/app/statistiche.py 30
"""
import os
import re
import sqlite3
import sys
import threading
from collections import Counter
from collections.abc import Iterable, Mapping
from contextlib import closing
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

ROMA = ZoneInfo("Europe/Rome")
# La provenienza la dichiara chi chiama: il tetto impedisce di riempire il disco con nomi inventati.
MAX_PROVENIENZE = 200

# I browser dichiarano tutti "Mozilla"; i programmi che lo imitano di solito si riconoscono da queste parole.
# "Cubot" è una marca di telefoni.
_ROBOT = re.compile(
    r"(?<!cu)bot|crawl|spider|slurp|preview|externalhit|headless|lighthouse|monitor|scanner|python|curl", re.I
)
_NOME_SITO = re.compile(r"[a-z0-9-]+(\.[a-z0-9-]+)+")


def e_un_robot(browser: str) -> bool:
    return "mozilla" not in browser.lower() or bool(_ROBOT.search(browser))


def sito_di_provenienza(referer: str, sito: str) -> str | None:
    """Solo il nome del sito (mai l'indirizzo completo); None se manca, non è valido o è il sito stesso."""
    try:
        nome = (urlsplit(referer).hostname or "").removeprefix("www.")
    except ValueError:
        return None
    proprio = sito.split(":")[0].lower().removeprefix("www.")
    if nome == proprio or len(nome) > 100 or not _NOME_SITO.fullmatch(nome):
        return None
    return nome


class Statistiche:
    """Conta in memoria; salva() somma i totali al database (l'app la chiama ogni minuto e alla chiusura)."""

    def __init__(self, db: Path, pagine: Iterable[str]):
        self._db = Path(db)
        self._pagine = frozenset(pagine)
        self._conti: Counter = Counter()
        self._lock = threading.Lock()
        self._giorno: date | None = None
        self._provenienze: set[str] = set()

    def registra(self, metodo: str, percorso: str, stato: int, intestazioni: Mapping[str, str]) -> None:
        if e_un_robot(intestazioni.get("user-agent", "")):
            return
        if metodo == "POST" and percorso == "/api/tema" and stato == 200:
            self._conta("tema", "calcolato")
            return
        # 304: il browser aveva già la pagina, ma qualcuno l'ha aperta.
        if metodo != "GET" or stato not in (200, 304) or percorso not in self._pagine:
            return
        if "prefetch" in (intestazioni.get("sec-purpose", "") + intestazioni.get("purpose", "")):
            return
        self._conta("pagina", percorso)
        nome = sito_di_provenienza(intestazioni.get("referer", ""), intestazioni.get("host", ""))
        if nome:
            self._conta("provenienza", nome)

    def _conta(self, tipo: str, voce: str) -> None:
        oggi = datetime.now(ROMA).date()
        with self._lock:
            if oggi != self._giorno:
                self._giorno, self._provenienze = oggi, set()
            if tipo == "provenienza":
                if voce not in self._provenienze and len(self._provenienze) >= MAX_PROVENIENZE:
                    voce = "(altri)"
                else:
                    self._provenienze.add(voce)
            self._conti[(oggi.isoformat(), tipo, voce)] += 1

    def salva(self) -> None:
        """In caso di errore i conteggi restano in memoria per il tentativo successivo."""
        with self._lock:
            conti, self._conti = self._conti, Counter()
        if not conti:
            return
        try:
            with closing(sqlite3.connect(self._db, timeout=5)) as con, con:
                con.execute(
                    "CREATE TABLE IF NOT EXISTS totali (giorno TEXT, tipo TEXT, voce TEXT, numero INTEGER NOT NULL,"
                    " PRIMARY KEY (giorno, tipo, voce)) WITHOUT ROWID"
                )
                con.executemany(
                    "INSERT INTO totali VALUES (?, ?, ?, ?)"
                    " ON CONFLICT (giorno, tipo, voce) DO UPDATE SET numero = numero + excluded.numero",
                    [(*chiave, n) for chiave, n in conti.items()],
                )
        except sqlite3.Error:
            with self._lock:
                self._conti.update(conti)
            raise


def pagine_html(frontend: Path) -> set[str]:
    """Gli indirizzi delle pagine del sito ("/", "/nodo-nord/", "/privacy.html"), senza la pagina non trovata."""
    pagine = set()
    for file in Path(frontend).rglob("*.html"):
        rel = "/" + file.relative_to(frontend).as_posix()
        if rel != "/404.html":
            pagine.add(rel.removesuffix("index.html"))
    return pagine


def riepilogo(db: Path, giorni: int, oggi: date | None = None) -> str:
    oggi = oggi or datetime.now(ROMA).date()
    dal = (oggi - timedelta(days=giorni - 1)).isoformat()
    righe = []
    if Path(db).exists():
        with closing(sqlite3.connect(f"{Path(db).resolve().as_uri()}?mode=ro", uri=True)) as con:
            righe = con.execute("SELECT * FROM totali WHERE giorno >= ?", (dal,)).fetchall()
    if not righe:
        return "Ancora nessuna visita registrata in questo periodo."

    per_giorno: dict[str, Counter] = {}
    per_voce: dict[str, Counter] = {"pagina": Counter(), "tema": Counter(), "provenienza": Counter()}
    for giorno, tipo, voce, n in righe:
        per_giorno.setdefault(giorno, Counter())[tipo] += n
        per_voce[tipo][voce] += n

    out = [f"Dal {dal} al {oggi.isoformat()}", "",
           f"Pagine aperte:   {per_voce['pagina'].total()}",
           f"Temi calcolati:  {per_voce['tema'].total()}", "",
           f"{'Giorno':<12}{'Pagine':>8}{'Temi':>8}"]
    out += [f"{g:<12}{c['pagina']:>8}{c['tema']:>8}" for g, c in sorted(per_giorno.items())]
    for tipo, titolo in (("pagina", "Pagine"), ("provenienza", "Siti di provenienza")):
        if per_voce[tipo]:
            out += ["", titolo] + [f"{n:>8}  {voce}" for voce, n in per_voce[tipo].most_common(30)]
    return "\n".join(out)


if __name__ == "__main__":
    percorso_db = os.environ.get("TK_STATS_DB")
    if not percorso_db:
        sys.exit("TK_STATS_DB non è impostata: il contatore è spento.")
    n_giorni = sys.argv[1] if len(sys.argv) > 1 else "30"
    if not n_giorni.isdigit() or not 1 <= int(n_giorni) <= 3660:
        sys.exit("Uso: python backend/app/statistiche.py [giorni, da 1 a 3660]")
    print(riepilogo(Path(percorso_db), int(n_giorni)))
