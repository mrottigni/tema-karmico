"""API del tema natale karmico. I dati di nascita non vengono mai registrati nei log."""
import os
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
from app.timeconv import local_to_utc

ROOT = Path(__file__).resolve().parents[2]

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
    limiter = RateLimiter(30)

    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.state.places = places

    @app.middleware("http")
    async def rate_limit(request: Request, call_next):
        if request.url.path.startswith("/api/"):
            # X-Real-IP è affidabile solo perché uvicorn ascolta su 127.0.0.1 dietro
            # Nginx, che lo imposta da $remote_addr.
            key = request.headers.get("x-real-ip") or (request.client.host if request.client else "?")
            if not limiter.allow(key, _time.monotonic()):
                return _err(429, "Troppe richieste, riprova tra un minuto")
        return await call_next(request)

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

    frontend = ROOT / "frontend"
    if os.environ.get("TK_DEV") == "1" and frontend.is_dir():
        app.mount("/", StaticFiles(directory=frontend, html=True), name="frontend")
    return app


app = create_app(
    Path(os.environ.get("TK_DATA_DIR", ROOT / "backend" / "data")),
    Path(os.environ.get("TK_TESTI_DIR", ROOT / "backend" / "testi")),
)
