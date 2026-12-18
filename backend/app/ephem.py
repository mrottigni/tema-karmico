"""Posizioni planetarie e case con Swiss Ephemeris (file .se1, niente fallback Moshier)."""
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import swisseph as swe

REQUIRED_FILES = ("sepl_18.se1", "semo_18.se1", "seas_18.se1")

BODIES: dict[str, int] = {
    "sole": swe.SUN,
    "luna": swe.MOON,
    "mercurio": swe.MERCURY,
    "venere": swe.VENUS,
    "marte": swe.MARS,
    "giove": swe.JUPITER,
    "saturno": swe.SATURN,
    "urano": swe.URANUS,
    "nettuno": swe.NEPTUNE,
    "plutone": swe.PLUTO,
    "nodo_nord": swe.TRUE_NODE,
    "chirone": swe.CHIRON,
    "lilith": swe.MEAN_APOG,
}

POLAR_LIMIT = 66.0


@dataclass(frozen=True)
class BodyPos:
    lon: float    # gradi eclittici 0-360
    speed: float  # gradi/giorno


@dataclass(frozen=True)
class Houses:
    cusps: list[float]  # cusps[0] = casa I
    asc: float
    mc: float
    system: str  # "placidus" | "porfirio"


def init_ephe(path: Path) -> None:
    missing = [f for f in REQUIRED_FILES if not (Path(path) / f).is_file()]
    if missing:
        raise RuntimeError(
            f"File effemeridi mancanti in {path}: {', '.join(missing)}. "
            "Esegui: python backend/scripts/fetch_ephe.py"
        )
    swe.set_ephe_path(str(path))


def julian_day(utc: datetime) -> float:
    utc = utc.astimezone(timezone.utc)
    hour = utc.hour + utc.minute / 60 + (utc.second + utc.microsecond / 1e6) / 3600
    return swe.julday(utc.year, utc.month, utc.day, hour)


def positions(jd: float) -> dict[str, BodyPos]:
    out: dict[str, BodyPos] = {}
    for name, body in BODIES.items():
        xx, flag = swe.calc_ut(jd, body, swe.FLG_SWIEPH | swe.FLG_SPEED)
        if not flag & swe.FLG_SWIEPH:
            raise RuntimeError(f"Swiss Ephemeris non ha usato i file .se1 per {name}")
        out[name] = BodyPos(lon=xx[0] % 360.0, speed=xx[3])
    return out


def houses(jd: float, lat: float, lon: float) -> Houses:
    if abs(lat) <= POLAR_LIMIT:
        hsys, system = b"P", "placidus"
    else:
        hsys, system = b"O", "porfirio"
    cusps, ascmc = swe.houses_ex(jd, lat, lon, hsys)
    return Houses(cusps=list(cusps[:12]), asc=ascmc[0], mc=ascmc[1], system=system)
