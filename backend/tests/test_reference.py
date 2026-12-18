"""Controllo di riferimento indipendente.

Confronta l'app (API pubblica, dati reali) con calcoli scritti qui in Python puro, senza pyswisseph,
da Jean Meeus, *Astronomical Algorithms* (2a ed.): giorno giuliano (cap. 7), tempo siderale (cap. 12),
obliquita' e nutazione (cap. 22), Sole (cap. 25), Luna, nodo e perigeo (cap. 47, tab. 47.A completa).

Saturno e Chirone non sono verificati in modo indipendente: usano lo stesso percorso Swiss Ephemeris
del Sole, quindi un errore sistematico li colpirebbe insieme.

Gli istanti UTC sono scritti a mano dalle regole orarie storiche (ora legale italiana 1970 e 1985,
ora standard norvegese 1990), non da tzdata; il test verifica anche che l'offset calcolato dall'app coincida.
"""
import math
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND = Path(__file__).resolve().parents[1]
DATA = BACKEND / "data"
TESTI = BACKEND / "testi"

pytestmark = pytest.mark.skipif(
    not (DATA / "cities.sqlite").exists() or not (DATA / "ephe" / "sepl_18.se1").exists(),
    reason="servono backend/data/cities.sqlite e le effemeridi in backend/data/ephe (vedi backend/data/README.md)",
)

rad = math.radians


def sind(x): return math.sin(rad(x))
def cosd(x): return math.cos(rad(x))


def diff(a: float, b: float) -> float:
    """Differenza angolare circolare in gradi (0..180)."""
    d = abs(a - b) % 360.0
    return min(d, 360.0 - d)


def julian_day(y, mo, d, h) -> float:
    """Meeus cap. 7, calendario gregoriano. h = ore decimali UT."""
    if mo <= 2:
        y, mo = y - 1, mo + 12
    a = y // 100
    b = 2 - a + a // 4
    return int(365.25 * (y + 4716)) + int(30.6001 * (mo + 1)) + d + h / 24.0 + b - 1524.5


def poly(T, *c):
    return sum(k * T**i for i, k in enumerate(c))


def nutation(T):
    """Cap. 22 (versione breve): (delta psi, delta eps) in gradi."""
    om = 125.04452 - 1934.136261 * T
    L = 280.4665 + 36000.7698 * T
    Lp = 218.3165 + 481267.8813 * T
    dpsi = -17.20 * sind(om) - 1.32 * sind(2 * L) - 0.23 * sind(2 * Lp) + 0.21 * sind(2 * om)
    deps = 9.20 * cosd(om) + 0.57 * cosd(2 * L) + 0.10 * cosd(2 * Lp) - 0.09 * cosd(2 * om)
    return dpsi / 3600.0, deps / 3600.0


def sun_apparent(T) -> float:
    """Cap. 25 con correzione per nutazione e aberrazione."""
    L0 = poly(T, 280.46646, 36000.76983, 0.0003032)
    M = poly(T, 357.52911, 35999.05029, -0.0001537)
    C = ((1.914602 - 0.004817 * T - 0.000014 * T * T) * sind(M)
         + (0.019993 - 0.000101 * T) * sind(2 * M) + 0.000289 * sind(3 * M))
    om = 125.04 - 1934.136 * T
    return (L0 + C - 0.00569 - 0.00478 * sind(om)) % 360.0


# Tabella 47.A, solo la colonna della longitudine: (D, M, M', F, somma_l in 1e-6 gradi)
MOON_L = [
    (0, 0, 1, 0, 6288774), (2, 0, -1, 0, 1274027), (2, 0, 0, 0, 658314), (0, 0, 2, 0, 213618),
    (0, 1, 0, 0, -185116), (0, 0, 0, 2, -114332), (2, 0, -2, 0, 58793), (2, -1, -1, 0, 57066),
    (2, 0, 1, 0, 53322), (2, -1, 0, 0, 45758), (0, 1, -1, 0, -40923), (1, 0, 0, 0, -34720),
    (0, 1, 1, 0, -30383), (2, 0, 0, -2, 15327), (0, 0, 1, 2, -12528), (0, 0, 1, -2, 10980),
    (4, 0, -1, 0, 10675), (0, 0, 3, 0, 10034), (4, 0, -2, 0, 8548), (2, 1, -1, 0, -7888),
    (2, 1, 0, 0, -6766), (1, 0, -1, 0, -5163), (1, 1, 0, 0, 4987), (2, -1, 1, 0, 4036),
    (2, 0, 2, 0, 3994), (4, 0, 0, 0, 3861), (2, 0, -3, 0, 3665), (0, 1, -2, 0, -2689),
    (2, 0, -1, 2, -2602), (2, -1, -2, 0, 2390), (1, 0, 1, 0, -2348), (2, -2, 0, 0, 2236),
    (0, 1, 2, 0, -2120), (0, 2, 0, 0, -2069), (2, -2, -1, 0, 2048), (2, 0, 1, -2, -1773),
    (2, 0, 0, 2, -1595), (4, -1, -1, 0, 1215), (0, 0, 2, 2, -1110), (3, 0, -1, 0, -892),
    (2, 1, 1, 0, -810), (4, -1, -2, 0, 759), (0, 2, -1, 0, -713), (2, 2, -1, 0, -700),
    (2, 1, -2, 0, 691), (2, -1, 0, -2, 596), (4, 0, 1, 0, 549), (0, 0, 4, 0, 537),
    (4, -1, 0, 0, 520), (1, 0, -2, 0, -487), (2, 1, 0, -2, -399), (0, 0, 2, -2, -381),
    (1, 1, 1, 0, 351), (3, 0, -2, 0, -340), (4, 0, -3, 0, 330), (2, -1, 2, 0, 327),
    (0, 2, 1, 0, -323), (1, 1, -1, 0, 299), (2, 0, 3, 0, 294), (2, 0, -1, -2, 0),
]


def moon_args(T):
    Lp = poly(T, 218.3164477, 481267.88123421, -0.0015786, 1 / 538841, -1 / 65194000)
    D = poly(T, 297.8501921, 445267.1114034, -0.0018819, 1 / 545868, -1 / 113065000)
    M = poly(T, 357.5291092, 35999.0502909, -0.0001536, 1 / 24490000)
    Mp = poly(T, 134.9633964, 477198.8675055, 0.0087414, 1 / 69699, -1 / 14712000)
    F = poly(T, 93.2720950, 483202.0175233, -0.0036539, -1 / 3526000, 1 / 863310000)
    return Lp, D, M, Mp, F


def moon_apparent(T) -> float:
    Lp, D, M, Mp, F = moon_args(T)
    E = 1 - 0.002516 * T - 0.0000074 * T * T
    s = 0.0
    for d, m, mp, f, c in MOON_L:
        s += c * E ** abs(m) * sind(d * D + m * M + mp * Mp + f * F)
    a1 = 119.75 + 131.849 * T
    a2 = 53.09 + 479264.290 * T
    s += 3958 * sind(a1) + 1962 * sind(Lp - F) + 318 * sind(a2)
    return (Lp + s / 1e6 + nutation(T)[0]) % 360.0


def true_node(T) -> float:
    _, D, M, Mp, F = moon_args(T)
    om = poly(T, 125.0445479, -1934.1362891, 0.0020754, 1 / 467441, -1 / 60616000)
    corr = (-1.4979 * sind(2 * (D - F)) - 0.1500 * sind(M) - 0.1226 * sind(2 * D)
            + 0.1176 * sind(2 * F) - 0.0801 * sind(2 * (Mp - F)))
    return (om + corr) % 360.0


def mean_apogee(T) -> float:
    """Perigeo medio (cap. 50) + 180 gradi."""
    return (poly(T, 83.3532465, 4069.0137287, -0.0103200, -1 / 80053, 1 / 18999000) + 180.0) % 360.0


def angles(jd_ut, T, lat, lon):
    """(ASC, MC) da tempo siderale apparente e obliquita' vera."""
    dpsi, deps = nutation(T)
    eps0 = 23.0 + 26.0 / 60 + 21.448 / 3600 - (46.8150 * T + 0.00059 * T * T - 0.001813 * T**3) / 3600
    eps = eps0 + deps
    gmst = (280.46061837 + 360.98564736629 * (jd_ut - 2451545.0) + 0.000387933 * T * T - T**3 / 38710000) % 360.0
    ramc = (gmst + dpsi * cosd(eps) + lon) % 360.0
    mc = math.degrees(math.atan2(sind(ramc), cosd(ramc) * cosd(eps))) % 360.0
    asc = math.degrees(math.atan2(cosd(ramc), -(sind(ramc) * cosd(eps) + math.tan(rad(lat)) * sind(eps)))) % 360.0
    # Le due intersezioni eclittica/orizzonte sono asc e asc+180: l'Ascendente e' quella a est del meridiano
    # (angolo orario negativo). Oltre il circolo polare la formula da sola puo' dare l'intersezione a ovest.
    ra = math.degrees(math.atan2(sind(asc) * cosd(eps), cosd(asc)))
    if sind(ramc - ra) > 0:
        asc = (asc + 180.0) % 360.0
    return asc, mc


# (etichetta, id GeoNames, data locale, ora locale, UTC atteso, offset atteso, DeltaT in s, sistema case)
CASI = [
    ("Roma 1970", 3169070, "1970-07-15", "10:00", datetime(1970, 7, 15, 8, 0), 2.0, 40.2, "placidus"),
    ("Milano 1985", 3173435, "1985-06-20", "08:15", datetime(1985, 6, 20, 6, 15), 2.0, 54.6, "placidus"),
    ("Roma 1966 ora legale", 3169070, "1966-07-20", "10:00", datetime(1966, 7, 20, 8, 0), 2.0, 38.0, "placidus"),
    ("Roma 1970 ora ignota", 3169070, "1970-07-15", None, datetime(1970, 7, 15, 10, 0), 2.0, 40.2, None),
    ("Tromso 1990", 3133895, "1990-01-10", "12:00", datetime(1990, 1, 10, 11, 0), 1.0, 56.9, "porfirio"),
]

MAX = {}  # delta massimi osservati per grandezza (stampati con -s)


def _track(name, delta, tol):
    MAX[name] = max(MAX.get(name, 0.0), delta)
    assert delta <= tol, f"{name}: delta {delta:.4f} gradi oltre la tolleranza {tol}"


@pytest.fixture(scope="module")
def client():
    from app.main import create_app

    return TestClient(create_app(DATA, TESTI))


def test_tromso_trovata_nel_db(client):
    assert [c.id for c in client.app.state.places.search("tromso")][0] == 3133895


@pytest.mark.parametrize("label,cid,data,ora,utc,off,dt,sistema", CASI, ids=[c[0] for c in CASI])
def test_riferimento_meeus(client, label, cid, data, ora, utc, off, dt, sistema):
    r = client.post("/api/tema", json={"data": data, "ora": ora, "citta_id": cid})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["fuso"]["offset"] == off  # l'offset dell'app coincide con la regola storica
    assert j["ruota"]["sistema"] == (sistema or j["ruota"]["sistema"])

    lat, lon = j["luogo"]["lat"], j["luogo"]["lon"]
    h = utc.hour + utc.minute / 60.0
    jd_ut = julian_day(utc.year, utc.month, utc.day, h)
    T_ut = (jd_ut - 2451545.0) / 36525.0
    T = (jd_ut + dt / 86400.0 - 2451545.0) / 36525.0  # tempo dinamico (JDE)

    pts = {p["chiave"]: p["lon"] for p in j["ruota"]["punti"]}
    _track("Sole", diff(pts["sole"], sun_apparent(T)), 0.1)
    _track("Luna", diff(pts["luna"], moon_apparent(T)), 0.1)
    _track("Nodo vero", diff(pts["nodo_nord"], true_node(T)), 0.1)
    _track("Lilith media", diff(pts["lilith"], mean_apogee(T)), 0.1)
    assert diff(pts["nodo_sud"], pts["nodo_nord"] + 180.0) < 1e-9

    if ora is None:  # ora ignota: mezzogiorno locale, nessun Ascendente ne' case
        assert j["ruota"]["asc"] is None and j["ruota"]["cuspidi"] is None
        return

    asc, mc = angles(jd_ut, T_ut, lat, lon)
    _track("Ascendente", diff(j["ruota"]["asc"], asc), 0.2)
    _track("MC", diff(j["ruota"]["cuspidi"][9], mc), 0.1)  # in Porfirio la cuspide 10 e' l'MC
    print(f"\n{label}: max delta finora {MAX}")
