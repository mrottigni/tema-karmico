import sqlite3
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app import statistiche as st
from app.main import create_app

BROWSER = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/143.0 Safari/537.36"


def visita(s, percorso="/", stato=200, metodo="GET", **intestazioni):
    s.registra(metodo, percorso, stato, {"user-agent": BROWSER, "host": "temakarmico.com", **intestazioni})


def totali(db):
    con = sqlite3.connect(db)
    try:
        return {(tipo, voce): n for tipo, voce, n in con.execute("SELECT tipo, voce, numero FROM totali")}
    finally:
        con.close()


@pytest.fixture
def db(tmp_path):
    return tmp_path / "s.sqlite"


@pytest.fixture
def s(db):
    return st.Statistiche(db, {"/", "/nodo-nord/"})


def test_somma_tra_un_salvataggio_e_l_altro(s, db):
    visita(s)
    s.salva()
    visita(s, stato=304)
    visita(s, "/nodo-nord/")
    s.salva()
    s.salva()
    assert totali(db) == {("pagina", "/"): 2, ("pagina", "/nodo-nord/"): 1}


def test_non_conta_cio_che_non_e_una_visita(s, db):
    visita(s, "/style.css")
    visita(s, "//nodo-nord/")
    visita(s, stato=404)
    visita(s, metodo="HEAD")
    visita(s, "/api/tema", metodo="POST", stato=422)
    visita(s, **{"sec-purpose": "prefetch;prerender"})
    s.salva()
    assert not db.exists()


@pytest.mark.parametrize("browser, robot", [
    (BROWSER, False),
    ("Mozilla/5.0 (Linux; Android 14; CUBOT KINGKONG) Chrome/143.0 Mobile Safari/537.36", False),
    ("Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)", True),
    ("Python-urllib/3.12", True),  # il controllo di salute del contenitore
    ("WhatsApp/2.23", True),
    ("", True),
])
def test_robot(browser, robot):
    assert st.e_un_robot(browser) is robot


@pytest.mark.parametrize("referer, atteso", [
    ("https://www.google.com/search?q=mario+rossi", "google.com"),
    ("https://temakarmico.com/nodo-nord/", None),
    ("https://www.temakarmico.com/", None),
    ("", None),
    ("https://[rotto", None),
    ("https://<script>.com/", None),
])
def test_provenienza_solo_nome_del_sito(referer, atteso):
    assert st.sito_di_provenienza(referer, "temakarmico.com") == atteso


def test_tetto_alle_provenienze(s, db, monkeypatch):
    monkeypatch.setattr(st, "MAX_PROVENIENZE", 2)
    for nome in ("a.it", "b.it", "c.it", "d.it", "a.it"):
        visita(s, referer=f"https://{nome}/")
    s.salva()
    t = totali(db)
    assert t[("provenienza", "a.it")] == 2 and t[("provenienza", "(altri)")] == 2
    assert ("provenienza", "c.it") not in t


def test_se_il_salvataggio_fallisce_i_conti_restano(tmp_path):
    cartella = tmp_path / "manca"
    s = st.Statistiche(cartella / "s.sqlite", {"/"})
    visita(s)
    with pytest.raises(sqlite3.Error):
        s.salva()
    cartella.mkdir()
    s.salva()
    assert totali(cartella / "s.sqlite") == {("pagina", "/"): 1}


def test_riepilogo(s, db):
    assert "nessuna visita" in st.riepilogo(db, 30)
    visita(s, referer="https://www.google.com/")
    visita(s, "/api/tema", metodo="POST")
    s.salva()
    testo = st.riepilogo(db, 30)
    assert "Pagine aperte:   1" in testo and "Temi calcolati:  1" in testo and "google.com" in testo
    assert "nessuna visita" in st.riepilogo(db, 30, oggi=date(2099, 1, 1))


def _app(ephe, places_db, fake_testi):
    return create_app(ephe.parent, fake_testi, cities_db=places_db)


def test_app_conta_e_salva_alla_chiusura(ephe, places_db, fake_testi, db, monkeypatch):
    monkeypatch.setenv("TK_FRONTEND", "1")
    monkeypatch.setenv("TK_STATS_DB", str(db))
    with TestClient(_app(ephe, places_db, fake_testi), headers={"user-agent": BROWSER}) as c:
        etag = c.get("/").headers["etag"]
        assert c.get("/", headers={"if-none-match": etag}).status_code == 304
        c.get("/nodo-nord/")
        c.get("/non-esiste/")
        corpo = {"data": "1970-07-15", "ora": "10:00", "citta_id": 3169070, "nome": "Segreto"}
        assert c.post("/api/tema", json=corpo).status_code == 200
    assert totali(db) == {("pagina", "/"): 2, ("pagina", "/nodo-nord/"): 1, ("tema", "calcolato"): 1}
    grezzo = db.read_bytes()
    assert b"Segreto" not in grezzo and b"1970-07-15" not in grezzo and b"testclient" not in grezzo


def test_disco_non_scrivibile_non_ferma_il_sito(ephe, places_db, fake_testi, tmp_path, monkeypatch):
    monkeypatch.setenv("TK_FRONTEND", "1")
    monkeypatch.setenv("TK_STATS_DB", str(tmp_path / "manca" / "s.sqlite"))
    with TestClient(_app(ephe, places_db, fake_testi), headers={"user-agent": BROWSER}) as c:
        assert c.get("/").status_code == 200
