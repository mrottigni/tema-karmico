from datetime import date, time

from app.chart import (
    KARMIC,
    NodeAspect,
    build_chart,
    find_node_aspects,
    format_degree,
    house_of,
    sign_of,
)
from app.ephem import BodyPos
from app.timeconv import local_to_utc


def test_sign_of():
    assert sign_of(0) == "ariete" and sign_of(359.99) == "pesci" and sign_of(30) == "toro"


def test_format_degree_never_rounds_to_30():
    assert format_degree(29.9999) == "29°59'" and format_degree(45.5) == "15°30'"


def test_house_of_wraps_zero_aries():
    cusps = [10, 40, 70, 100, 130, 160, 190, 220, 250, 280, 310, 350]
    assert house_of(355, cusps) == 12 and house_of(5, cusps) == 12 and house_of(10, cusps) == 1


def test_south_node_opposite(chart_rome):
    n, s = chart_rome.karmic[0], chart_rome.karmic[1]
    assert abs((s.lon - n.lon) % 360 - 180) < 1e-9


def test_karmic_order_and_houses(chart_rome):
    assert [p.key for p in chart_rome.karmic] == KARMIC
    assert all(p.house is not None and 1 <= p.house <= 12 for p in chart_rome.karmic)
    assert [p.key for p in chart_rome.wheel_points] == KARMIC + ["sole", "luna"]
    assert chart_rome.house_system == "placidus" and len(chart_rome.cusps) == 12


def test_south_node_retro_follows_north(chart_rome):
    n, s = chart_rome.karmic[0], chart_rome.karmic[1]
    assert n.retro == s.retro


def test_unknown_time_has_no_houses(chart_no_time):
    c = chart_no_time
    assert c.cusps is None and c.twelfth is None and c.summary["ascendente"] is None
    assert all(p.house is None for p in c.karmic)
    assert "ora_sconosciuta" in c.warnings


def test_node_aspect_orb():
    pos = {
        "nodo_nord": BodyPos(120, -0.05),
        "sole": BodyPos(125, 1),
        "luna": BodyPos(302, 13),
        "marte": BodyPos(128, 0.5),
    }
    assert find_node_aspects(pos) == [NodeAspect("sole", "nodo_nord"), NodeAspect("luna", "nodo_sud")]


def test_twelfth_house(chart_rome):
    t = chart_rome.twelfth
    assert t["sign"] == sign_of(chart_rome.cusps[11])
    assert isinstance(t["planets"], list)


def test_porphyry_warning(ephe):
    c = build_chart(local_to_utc(date(1990, 1, 1), time(12, 0), "Europe/Oslo"), 69.65, 18.96)
    assert "case_porfirio" in c.warnings
