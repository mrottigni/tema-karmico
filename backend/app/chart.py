"""Assemblaggio del tema natale karmico: segni, case, punti karmici, aspetti ai nodi."""
from dataclasses import dataclass

from app.ephem import BodyPos, houses, julian_day, positions
from app.timeconv import UtcResult

SIGNS = [
    "ariete", "toro", "gemelli", "cancro", "leone", "vergine",
    "bilancia", "scorpione", "sagittario", "capricorno", "acquario", "pesci",
]
PLANETS = [
    "sole", "luna", "mercurio", "venere", "marte",
    "giove", "saturno", "urano", "nettuno", "plutone",
]
KARMIC = ["nodo_nord", "nodo_sud", "saturno", "plutone", "chirone", "lilith"]

_RETRO_PLANETS = PLANETS[2:]  # da mercurio a plutone
_TWELFTH_KEYS = PLANETS + ["nodo_nord", "nodo_sud", "chirone", "lilith"]


@dataclass(frozen=True)
class Point:
    key: str
    lon: float
    sign: str
    degree: str
    house: int | None
    retro: bool


@dataclass(frozen=True)
class NodeAspect:
    planet: str
    node: str  # "nodo_nord" (congiunzione) | "nodo_sud" (opposizione al Nord)


@dataclass(frozen=True)
class Chart:
    utc: UtcResult
    house_system: str | None
    cusps: list[float] | None
    asc: float | None
    karmic: list[Point]
    summary: dict[str, str | None]
    retrograde: list[str]
    twelfth: dict | None
    node_aspects: list[NodeAspect]
    wheel_points: list[Point]
    warnings: list[str]


def sign_of(lon: float) -> str:
    return SIGNS[int((lon % 360.0) // 30) % 12]


def format_degree(lon: float) -> str:
    """Gradi e minuti nel segno, per troncamento (mai "30°00'")."""
    within = (lon % 360.0) % 30.0
    deg = int(within)
    minutes = min(int((within - deg) * 60), 59)
    return f"{deg}°{minutes:02d}'"


def house_of(lon: float, cusps: list[float]) -> int:
    for i in range(12):
        start, end = cusps[i], cusps[(i + 1) % 12]
        if (lon - start) % 360.0 < (end - start) % 360.0:
            return i + 1
    return 12  # solo per errori di arrotondamento


def _distance(a: float, b: float) -> float:
    d = abs(a - b) % 360.0
    return min(d, 360.0 - d)


def find_node_aspects(pos: dict[str, BodyPos], orb: float = 6.0) -> list[NodeAspect]:
    north = pos["nodo_nord"].lon
    south = (north + 180.0) % 360.0
    out: list[NodeAspect] = []
    for planet in PLANETS:
        if planet not in pos:
            continue
        lon = pos[planet].lon
        if _distance(lon, north) <= orb:
            out.append(NodeAspect(planet, "nodo_nord"))
        elif _distance(lon, south) <= orb:
            out.append(NodeAspect(planet, "nodo_sud"))
    return out


def build_chart(utc: UtcResult, lat: float, lon: float) -> Chart:
    jd = julian_day(utc.utc)
    pos = positions(jd)
    north = pos["nodo_nord"]
    pos["nodo_sud"] = BodyPos((north.lon + 180.0) % 360.0, north.speed)

    h = None if utc.time_unknown else houses(jd, lat, lon)
    cusps = h.cusps if h else None

    def point(key: str) -> Point:
        p = pos[key]
        return Point(
            key=key,
            lon=p.lon,
            sign=sign_of(p.lon),
            degree=format_degree(p.lon),
            house=house_of(p.lon, cusps) if cusps else None,
            retro=p.speed < 0,
        )

    karmic = [point(k) for k in KARMIC]
    wheel = karmic + [point("sole"), point("luna")]

    twelfth = None
    if cusps:
        twelfth = {
            "sign": sign_of(cusps[11]),
            "planets": [k for k in _TWELFTH_KEYS if house_of(pos[k].lon, cusps) == 12],
        }

    warnings = list(utc.warnings)
    if h and h.system == "porfirio":
        warnings.append("case_porfirio")

    return Chart(
        utc=utc,
        house_system=h.system if h else None,
        cusps=cusps,
        asc=h.asc if h else None,
        karmic=karmic,
        summary={
            "sole": sign_of(pos["sole"].lon),
            "luna": sign_of(pos["luna"].lon),
            "ascendente": sign_of(h.asc) if h else None,
        },
        retrograde=[k for k in _RETRO_PLANETS if pos[k].speed < 0],
        twelfth=twelfth,
        node_aspects=find_node_aspects(pos),
        wheel_points=wheel,
        warnings=warnings,
    )
