"""Conversione di data/ora locale di nascita in UTC, con avvisi."""
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class UtcResult:
    utc: datetime
    offset_hours: float
    is_dst: bool
    time_unknown: bool
    warnings: list[str]


def local_to_utc(
    d: date, t: time | None, tz_name: str, offset_override: float | None = None
) -> UtcResult:
    warnings: list[str] = []
    time_unknown = t is None
    if time_unknown:
        t = time(12, 0)
        warnings.append("ora_sconosciuta")
    naive = datetime.combine(d, t)

    if offset_override is not None:
        offset = timedelta(hours=offset_override)
        warnings.append("fuso_manuale")
        utc = (naive - offset).replace(tzinfo=timezone.utc)
        return UtcResult(utc, float(offset_override), False, time_unknown, warnings)

    tz = ZoneInfo(tz_name)
    local = naive.replace(tzinfo=tz, fold=0)
    utc = local.astimezone(timezone.utc)
    if utc.astimezone(tz).replace(tzinfo=None) != naive:
        warnings.append("ora_inesistente")
    elif local.utcoffset() != naive.replace(tzinfo=tz, fold=1).utcoffset():
        warnings.append("ora_ambigua")
    if tz_name == "Europe/Rome" and 1940 <= d.year <= 1946:
        warnings.append("italia_1940_1946")

    offset_hours = local.utcoffset().total_seconds() / 3600
    is_dst = local.dst() != timedelta(0)
    return UtcResult(utc, offset_hours, is_dst, time_unknown, warnings)
