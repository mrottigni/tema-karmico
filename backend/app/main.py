"""API del tema natale karmico. I dati di nascita non vengono mai registrati nei log."""
import asyncio
import logging
import mimetypes
import os
import sqlite3
from contextlib import asynccontextmanager
import threading
import time as _time
from datetime import date, time
from pathlib import Path
from zoneinfo import ZoneInfoNotFoundError

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.chart import build_chart
from app.ephem import init_ephe
from app.places import Places
from app.ratelimit import RateLimiter
from app.readings import Readings
from app.statistiche import Statistiche, pagine_html
from app.timeconv import local_to_utc

ROOT = Path(__file__).resolve().parents[2]
log = logging.getLogger("uvicorn.error")

# L'immagine slim non conosce woff2: senza questa riga i caratteri uscirebbero come octet-stream.
mimetypes.add_type("font/woff2", ".woff2")

# Le richieste all'API sono piccole (poche decine di byte): oltre questo limite si rifiutano.
MAX_CORPO = 8192

# Intestazioni di sicurezza su ogni risposta. La CSP vieta script e stili inline e risorse
# esterne: il frontend è scritto di conseguenza. HSTS lo aggiunge Traefik (solo in https).
INTESTAZIONI_SICUREZZA = {
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "geolocation=(), camera=(), microphone=()",
}

AVVISI_IT = {
    "ora_sconosciuta": "Senza l'ora di nascita il tema è calcolato per mezzogiorno: Ascendente, case e XII casa non sono disponibili, e la posizione della Luna (che si sposta di circa 13° al giorno) potrebbe essere in un segno diverso. Anche i Nodi possono variare di qualche frazione di grado.",
    "ora_ambigua": "L'ora indicata cade nel cambio dell'ora legale ed è ambigua: è stata usata la prima occorrenza.",
    "ora_inesistente": "L'ora indicata non esiste a causa del cambio dell'ora legale: è stata adattata automaticamente.",
    "italia_1940_1946": "Tra il 1940 e il 1946 l'Italia ha usato regimi orari irregolari: verifica l'ora di nascita.",
    "fuso_manuale": "È stato usato lo scostamento da UTC indicato manualmente.",
    "case_porfirio": "A latitudini estreme le case sono calcolate con il sistema di Porfirio.",
}


class TemaIn(BaseModel):
    data: str
    ora: str | None = None
    citta_id: int = Field(ge=1, le=2**63 - 1)
    scostamento_utc: float | None = None
    nome: str | None = Field(default=None, max_length=100)


class ApiError(Exception):
    def __init__(self, status: int, message: str):
        self.status, self.message = status, message


def _err(status: int, message: str) -> JSONResponse:
    return JSONResponse({"errore": message}, status_code=status)


def _parse_date(s: str) -> date:
    try:
        d = date.fromisoformat(s)
    except ValueError:
        raise ApiError(422, "Data non valida")
    if not 1900 <= d.year <= 2100:
        raise ApiError(422, "La data deve essere tra il 1900 e il 2100")
    return d


def _parse_time(s: str | None) -> time | None:
    if s is None:
        return None
    try:
        if len(s) != 5 or s[2] != ":":
            raise ValueError
        return time.fromisoformat(s)
    except ValueError:
        raise ApiError(422, "Ora non valida")


def create_app(data_dir: Path, testi_dir: Path, cities_db: Path | None = None) -> FastAPI:
    data_dir = Path(data_dir)
    ephe_dir = data_dir / "ephe"
    init_ephe(ephe_dir)  # fallisce subito se mancano i file
    # Il percorso delle effemeridi di pyswisseph è per-thread: va impostato
    # in ogni thread del pool che serve le richieste.
    local = threading.local()

    def ensure_ephe() -> None:
        if not getattr(local, "ready", False):
            init_ephe(ephe_dir)
            local.ready = True
    places = Places(cities_db or data_dir / "cities.sqlite")
    readings = Readings(Path(testi_dir))
    # Le ricerche delle città partono mentre si scrive (anche cancellando), quindi hanno un limite più largo
    # dei calcoli; i due limiti sono separati, così le ricerche non consumano i calcoli e viceversa.
    limiti = {"ricerche": RateLimiter(120), "calcoli": RateLimiter(30)}

    frontend = ROOT / "frontend"
    # Senza TK_STATS_DB il contatore delle visite è spento (sviluppo e test).
    db_statistiche = os.environ.get("TK_STATS_DB")
    statistiche = Statistiche(Path(db_statistiche), pagine_html(frontend)) if db_statistiche else None

    def salva_statistiche() -> None:
        # Un disco pieno o non scrivibile non deve mai fermare il sito.
        if statistiche:
            try:
                statistiche.salva()
            except sqlite3.Error as exc:
                log.warning("Statistiche non salvate: %s", exc)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        # Gli IP del limitatore si cancellano ogni minuto anche se non arrivano richieste.
        async def pulizia():
            while True:
                await asyncio.sleep(60)
                for limiter in limiti.values():
                    limiter.pulisci(_time.monotonic())
                await asyncio.to_thread(salva_statistiche)
        compito = asyncio.create_task(pulizia())
        try:
            yield
        finally:
            compito.cancel()
            salva_statistiche()

    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.state.places = places

    @app.middleware("http")
    async def rate_limit(request: Request, call_next):
        if request.url.path.startswith("/api/"):
            # X-Real-IP è affidabile solo perché il contenitore non pubblica porte: si arriva
            # solo da Traefik, che scarta l'X-Real-IP del client e lo riscrive con il suo IP.
            key = request.headers.get("x-real-ip") or (request.client.host if request.client else "?")
            limiter = limiti["ricerche" if request.url.path == "/api/citta" else "calcoli"]
            if not limiter.allow(key, _time.monotonic()):
                return _err(429, "Troppe richieste, riprova tra un minuto")
            if request.method == "POST":
                lunghezza = request.headers.get("content-length")
                if lunghezza is None or not lunghezza.isdigit():
                    return _err(411, "Lunghezza della richiesta mancante")
                if int(lunghezza) > MAX_CORPO:
                    return _err(413, "Richiesta troppo grande")
        return await call_next(request)

    @app.middleware("http")
    async def intestazioni(request: Request, call_next):
        risposta = await call_next(request)
        for nome, valore in INTESTAZIONI_SICUREZZA.items():
            risposta.headers.setdefault(nome, valore)
        # Pagine, script e stili: il browser chiede ogni volta se sono cambiati (con l'ETag costa poco),
        # così dopo un aggiornamento nessuno resta con il vecchio app.js. Le risposte dell'API non si conservano.
        risposta.headers.setdefault(
            "Cache-Control", "no-store" if request.url.path.startswith("/api/") else "no-cache"
        )
        if statistiche:
            statistiche.registra(request.method, request.url.path, risposta.status_code, request.headers)
        return risposta

    @app.exception_handler(RequestValidationError)
    async def on_validation(request: Request, exc: RequestValidationError):
        return _err(422, "Richiesta non valida")

    @app.exception_handler(ApiError)
    async def on_api_error(request: Request, exc: ApiError):
        return _err(exc.status, exc.message)

    @app.get("/api/citta")
    def citta(q: str = ""):
        return [
            {
                "id": c.id, "nome": c.name, "regione": c.region, "provincia": c.province,
                "nazione": c.country, "lat": c.lat, "lon": c.lon, "fuso": c.tz,
            }
            for c in places.search(q, 10)
        ]

    @app.post("/api/tema")
    def tema(body: TemaIn):
        d = _parse_date(body.data)
        t = _parse_time(body.ora)
        off = body.scostamento_utc
        if off is not None and not -12 <= off <= 14:
            raise ApiError(422, "Scostamento da UTC non valido")
        city = places.get(body.citta_id)
        if city is None:
            raise ApiError(404, "Città non trovata")
        try:
            utc = local_to_utc(d, t, city.tz, off)
        except ZoneInfoNotFoundError:
            raise ApiError(422, "Fuso orario della città non valido")
        ensure_ephe()
        chart = build_chart(utc, city.lat, city.lon)
        return {
            "nome": body.nome,
            "luogo": {
                "nome": city.name, "regione": city.region, "provincia": city.province,
                "nazione": city.country, "lat": city.lat, "lon": city.lon,
            },
            "fuso": {"offset": utc.offset_hours, "ora_legale": utc.is_dst, "manuale": off is not None},
            "avvisi": [{"codice": w, "messaggio": AVVISI_IT[w]} for w in chart.warnings],
            "sintesi": chart.summary,
            "ruota": {
                "cuspidi": chart.cusps,
                "asc": chart.asc,
                "sistema": chart.house_system,
                "punti": [
                    {"chiave": p.key, "lon": p.lon, "segno": p.sign, "grado": p.degree, "casa": p.house, "retro": p.retro}
                    for p in chart.wheel_points
                ],
            },
            "sezioni": [
                {"chiave": s.key, "titolo": s.title, "posizione": s.position, "paragrafi": s.paragraphs}
                for s in readings.resolve(chart)
            ],
        }

    # TK_FRONTEND=1 nel contenitore di produzione, TK_DEV=1 in sviluppo: l'app consegna anche le pagine.
    if "1" in (os.environ.get("TK_FRONTEND"), os.environ.get("TK_DEV")) and frontend.is_dir():
        app.mount("/", StaticFiles(directory=frontend, html=True), name="frontend")
    return app


app = create_app(
    Path(os.environ.get("TK_DATA_DIR", ROOT / "backend" / "data")),
    Path(os.environ.get("TK_TESTI_DIR", ROOT / "backend" / "testi")),
)
