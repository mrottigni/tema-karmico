from datetime import date, datetime, time, timezone

from app.timeconv import local_to_utc


def test_rome_summer_1970_is_dst():
    r = local_to_utc(date(1970, 7, 15), time(10, 0), "Europe/Rome")
    assert r.utc == datetime(1970, 7, 15, 8, 0, tzinfo=timezone.utc)
    assert r.offset_hours == 2.0 and r.is_dst


def test_rome_winter_1970():
    r = local_to_utc(date(1970, 1, 15), time(10, 0), "Europe/Rome")
    assert r.offset_hours == 1.0 and not r.is_dst


def test_rome_summer_1960_no_dst():
    assert local_to_utc(date(1960, 7, 15), time(10, 0), "Europe/Rome").offset_hours == 1.0


def test_unknown_time_uses_noon():
    r = local_to_utc(date(1980, 5, 1), None, "Europe/Rome")
    assert r.time_unknown and r.utc.hour == 10 and "ora_sconosciuta" in r.warnings


def test_ambiguous_time_first_occurrence():
    r = local_to_utc(date(2023, 10, 29), time(2, 30), "Europe/Rome")
    assert r.offset_hours == 2.0 and "ora_ambigua" in r.warnings


def test_nonexistent_time_warns():
    assert "ora_inesistente" in local_to_utc(date(2023, 3, 26), time(2, 30), "Europe/Rome").warnings


def test_italy_1940s_warning():
    assert "italia_1940_1946" in local_to_utc(date(1944, 6, 1), time(9, 0), "Europe/Rome").warnings


def test_manual_override():
    r = local_to_utc(date(1944, 6, 1), time(9, 0), "Europe/Rome", offset_override=2.0)
    assert r.utc.hour == 7 and r.offset_hours == 2.0 and "fuso_manuale" in r.warnings
    assert "italia_1940_1946" not in r.warnings and not r.is_dst
