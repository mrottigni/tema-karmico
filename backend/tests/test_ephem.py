from datetime import datetime, timezone

import pytest
import swisseph as swe

from app.ephem import BODIES, init_ephe, houses, julian_day, positions

J2000 = julian_day(datetime(2000, 1, 1, 12, 0, tzinfo=timezone.utc))


@pytest.fixture(autouse=True)
def _ephe(ephe):
    pass


def test_julian_day_j2000():
    assert abs(J2000 - 2451545.0) < 1e-6


def test_sun_j2000():
    assert abs(positions(J2000)["sole"].lon - 280.37) < 0.02


def test_pluto_j2000_sagittarius():
    assert 250.5 < positions(J2000)["plutone"].lon < 252.5


def test_true_node_near_mean():
    assert abs(positions(J2000)["nodo_nord"].lon - 125.04) < 2.0


def test_chiron_available():
    assert 0 <= positions(J2000)["chirone"].lon < 360


def test_lilith_available():
    assert 0 <= positions(J2000)["lilith"].lon < 360


def test_all_bodies_use_swiss_ephemeris_files():
    for name, body in BODIES.items():
        _, flag = swe.calc_ut(J2000, body, swe.FLG_SWIEPH | swe.FLG_SPEED)
        assert flag & swe.FLG_SWIEPH, name


def test_positions_raises_without_swieph(monkeypatch):
    monkeypatch.setattr(swe, "calc_ut", lambda jd, b, f: ((0.0,) * 6, swe.FLG_MOSEPH))
    with pytest.raises(RuntimeError):
        positions(J2000)


def test_houses_rome_placidus():
    h = houses(J2000, 41.89, 12.48)
    assert h.system == "placidus" and len(h.cusps) == 12 and h.cusps[0] == h.asc


def test_houses_tromso_porphyry():
    h = houses(J2000, 69.65, 18.96)
    assert h.system == "porfirio" and len(h.cusps) == 12 and h.cusps[0] == h.asc


def test_missing_ephe_raises(tmp_path):
    with pytest.raises(RuntimeError, match="seas_18.se1"):
        init_ephe(tmp_path)
