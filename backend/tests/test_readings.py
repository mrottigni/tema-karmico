import json

from app.chart import SIGNS
from app.readings import Readings, validate_file


def write_nodo_nord_with_defects(tmp_path):
    words = lambda n: " ".join(["lorem"] * n)  # noqa: E731
    data = {
        "titolo": "Nodo Nord",
        "segni": {s: words(100) for s in SIGNS if s != "pesci"},
        "case": {str(i): words(20 if i == 3 else 100) for i in range(1, 13)},
    }
    p = tmp_path / "nodo_nord.json"
    p.write_text(json.dumps(data), encoding="utf-8")
    return p


def test_resolve_order_and_positions(fake_testi, chart_rome):
    s = Readings(fake_testi).resolve(chart_rome)
    assert [x.key for x in s][:6] == ["nodo_nord", "nodo_sud", "saturno", "plutone", "chirone", "lilith"]
    assert len(s[0].paragraphs) == 2 and "Casa" in s[0].position
    assert s[0].title == "Titolo nodo_nord"


def test_resolve_rome_tail_sections(fake_testi, chart_rome):
    s = Readings(fake_testi).resolve(chart_rome)
    keys = [x.key for x in s]
    assert keys[6:] == ["dodicesima", "retrogradi", "aspetti_nodi"]
    dodicesima, retro, aspetti = s[6], s[7], s[8]
    assert dodicesima.position.startswith("Cuspide in ")
    assert len(dodicesima.paragraphs) == 2
    assert dodicesima.paragraphs[1].startswith("In XII casa: ") and "Venere" in dodicesima.paragraphs[1]
    assert "Nettuno" in retro.position
    assert all(p.startswith(f"{n}: ") for p, n in zip(retro.paragraphs, retro.position.split(", ")))
    assert aspetti.position == "Venere sul Nodo Sud"
    assert aspetti.paragraphs[0].startswith("Venere sul Nodo Sud: ")


def test_position_format(fake_testi, chart_rome):
    s = Readings(fake_testi).resolve(chart_rome)
    p = chart_rome.karmic[0]
    expected = f"{p.sign.capitalize()} {p.degree} · Casa "
    assert s[0].position.startswith(expected)
    for sec, pt in zip(s[:6], chart_rome.karmic):
        assert sec.position.endswith(" · retrogrado") == pt.retro


def test_resolve_unknown_time_one_paragraph(fake_testi, chart_no_time):
    s = Readings(fake_testi).resolve(chart_no_time)
    assert len(s[0].paragraphs) == 1 and all(x.key != "dodicesima" for x in s)
    assert "Casa" not in s[0].position


def test_validate_reports_missing_and_length(tmp_path):
    errs = validate_file(write_nodo_nord_with_defects(tmp_path))
    assert len(errs) == 2 and any("pesci" in e for e in errs) and any("3" in e and "20" in e for e in errs)


def test_validate_ok_on_fake(fake_testi):
    assert validate_file(fake_testi / "retrogradi.json") == []
    assert validate_file(fake_testi / "nope.json") != []


def test_init_fails_fast_on_structural_errors(fake_testi):
    import pytest

    p = fake_testi / "nodo_nord.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    del data["segni"]["pesci"]
    p.write_text(json.dumps(data), encoding="utf-8")
    (fake_testi / "lilith.json").unlink()
    with pytest.raises(ValueError) as e:
        Readings(fake_testi)
    msg = str(e.value)
    assert "nodo_nord.segni.pesci" in msg and "lilith" in msg


def test_init_ignores_word_count(fake_testi, chart_rome):
    p = fake_testi / "nodo_nord.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    data["segni"]["pesci"] = "poche parole"
    p.write_text(json.dumps(data), encoding="utf-8")
    assert validate_file(p) != []
    assert Readings(fake_testi).resolve(chart_rome)


def test_validate_non_object_root(tmp_path):
    p = tmp_path / "nodo_nord.json"
    p.write_text("[1, 2]", encoding="utf-8")
    assert len(validate_file(p)) == 1
    p.write_text("{rotto", encoding="utf-8")
    assert len(validate_file(p)) == 1
