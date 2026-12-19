import pytest
from fastapi.testclient import TestClient

from app.main import AVVISI_IT, create_app
from app.ratelimit import RateLimiter


@pytest.fixture
def client(ephe, places_db, fake_testi):
    app = create_app(ephe.parent, fake_testi, cities_db=places_db)
    return TestClient(app)


def post(client, **over):
    body = {"data": "1970-07-15", "ora": "10:00", "citta_id": 3169070, "scostamento_utc": None, "nome": None}
    body.update(over)
    return client.post("/api/tema", json=body)


def test_citta(client):
    j = client.get("/api/citta?q=rom").json()
    assert j[0]["nome"] == "Roma"
    assert set(j[0]) == {"id", "nome", "regione", "provincia", "nazione", "lat", "lon", "fuso"}


def test_citta_query_corta(client):
    assert client.get("/api/citta?q=r").json() == []


def test_tema_ok(client):
    r = post(client)
    j = r.json()
    assert r.status_code == 200 and j["fuso"]["offset"] == 2.0 and len(j["ruota"]["cuspidi"]) == 12
    assert j["sezioni"][0]["chiave"] == "nodo_nord"
    assert j["luogo"]["nome"] == "Roma" and "provincia" in j["luogo"]
    assert j["fuso"] == {"offset": 2.0, "ora_legale": True, "manuale": False}
    assert j["ruota"]["punti"][0].keys() == {"chiave", "lon", "segno", "grado", "casa", "retro"}
    assert set(j["sintesi"]) == {"sole", "luna", "ascendente"}


def test_tema_senza_ora(client):
    j = post(client, ora=None).json()
    assert j["ruota"]["cuspidi"] is None and j["ruota"]["asc"] is None
    msg = next(a["messaggio"] for a in j["avvisi"] if a["codice"] == "ora_sconosciuta")
    assert "Luna" in msg and "Nodi" in msg


def test_create_app_fails_without_cities_db(ephe, fake_testi, tmp_path):
    with pytest.raises(FileNotFoundError):
        create_app(ephe.parent, fake_testi, cities_db=tmp_path / "manca.sqlite")


def test_tema_scostamento_manuale(client):
    j = post(client, scostamento_utc=5.5).json()
    assert j["fuso"]["manuale"] is True and j["fuso"]["offset"] == 5.5


@pytest.mark.parametrize("data", ["1970-02-31", "1899-12-31", "2101-01-01", "ieri"])
def test_tema_data_invalida(client, data):
    r = post(client, data=data)
    assert r.status_code == 422 and "errore" in r.json()


@pytest.mark.parametrize("ora", ["25:00", "10:60", "mezzogiorno"])
def test_tema_ora_invalida(client, ora):
    r = post(client, ora=ora)
    assert r.status_code == 422 and r.json()["errore"] == "Ora non valida"


@pytest.mark.parametrize("off", [-12.5, 14.5, 99])
def test_tema_scostamento_invalido(client, off):
    r = post(client, scostamento_utc=off)
    assert r.status_code == 422 and "errore" in r.json()


def test_tema_corpo_malformato(client):
    r = client.post("/api/tema", json={"data": "1970-07-15"})
    assert r.status_code == 422 and isinstance(r.json()["errore"], str)


def test_tema_citta_inesistente(client):
    r = post(client, citta_id=1)
    assert r.status_code == 404 and r.json() == {"errore": "Città non trovata"}


def test_fuso_citta_non_valido(ephe, places_db, fake_testi, monkeypatch):
    from app.places import City

    app = create_app(ephe.parent, fake_testi, cities_db=places_db)
    monkeypatch.setattr(
        app.state.places, "get", lambda _id: City(1, "X", "", "", "XX", 0.0, 0.0, "Non/Esiste")
    )
    r = post(TestClient(app), citta_id=1)
    assert r.status_code == 422 and r.json()["errore"] == "Fuso orario della città non valido"


def test_avviso_tradotto(client):
    j = post(client, data="1944-06-01", ora="09:00").json()
    assert any(a["codice"] == "italia_1940_1946" and a["messaggio"] for a in j["avvisi"])


def test_avvisi_it_completo():
    codes = {"ora_sconosciuta", "ora_ambigua", "ora_inesistente", "italia_1940_1946", "fuso_manuale", "case_porfirio"}
    assert codes <= set(AVVISI_IT) and all(AVVISI_IT[c] for c in codes)


def test_rate_limit():
    rl = RateLimiter(30)
    assert all(rl.allow("1.2.3.4", 0) for _ in range(30)) and not rl.allow("1.2.3.4", 1) and rl.allow("1.2.3.4", 61)


def test_rate_limit_per_chiave():
    rl = RateLimiter(1)
    assert rl.allow("a", 0) and not rl.allow("a", 1) and rl.allow("b", 1)


def test_rate_limit_http(client):
    h = {"X-Real-IP": "9.9.9.9"}
    codes = [client.get("/api/citta?q=rom", headers=h).status_code for _ in range(121)]
    assert codes[:120] == [200] * 120 and codes[120] == 429
    r = client.get("/api/citta?q=rom", headers=h)
    assert r.json() == {"errore": "Troppe richieste, riprova tra un minuto"}
    assert client.get("/api/citta?q=rom", headers={"X-Real-IP": "8.8.8.8"}).status_code == 200


def test_rate_limit_solo_api(client):
    for _ in range(40):
        client.get("/altro", headers={"X-Real-IP": "7.7.7.7"})
    assert client.get("/api/citta?q=rom", headers={"X-Real-IP": "7.7.7.7"}).status_code == 200


@pytest.mark.parametrize("cid", [10**30, 0, -5])
def test_citta_id_fuori_intervallo(client, cid):
    r = post(client, citta_id=cid)
    assert r.status_code == 422 and "errore" in r.json()


def test_richieste_parallele(client):
    from concurrent.futures import ThreadPoolExecutor

    # Evita il rate limit (30/min): chiavi diverse per ogni richiesta.
    def tema(i):
        body = {"data": "1970-07-15", "ora": "10:00", "citta_id": 3169070}
        return client.post("/api/tema", json=body, headers={"X-Real-IP": f"10.0.0.{i}"})

    def citta(i):
        return client.get("/api/citta?q=rom", headers={"X-Real-IP": f"10.1.0.{i}"})

    seq_t, seq_c = tema(100).json(), citta(100).json()
    with ThreadPoolExecutor(20) as ex:
        ts = list(ex.map(tema, range(20)))
        cs = list(ex.map(citta, range(20)))
    assert all(r.status_code == 200 and r.json() == seq_t for r in ts)
    assert all(r.status_code == 200 and r.json() == seq_c for r in cs)


def test_intestazioni_sicurezza(client):
    for r in (client.get("/api/citta?q=rom"), post(client, data="ieri")):
        assert "script-src 'self'" in r.headers["content-security-policy"]
        assert r.headers["x-content-type-options"] == "nosniff"
        assert r.headers["referrer-policy"] == "no-referrer"


def test_corpo_troppo_grande(client):
    r = client.post("/api/tema", content=b"x" * 9000, headers={"content-type": "application/json"})
    assert r.status_code == 413 and r.json() == {"errore": "Richiesta troppo grande"}
    assert r.headers["x-content-type-options"] == "nosniff"


def test_pagine_servite_solo_con_tk_frontend(ephe, places_db, fake_testi, monkeypatch):
    monkeypatch.delenv("TK_DEV", raising=False)
    monkeypatch.delenv("TK_FRONTEND", raising=False)
    assert TestClient(create_app(ephe.parent, fake_testi, cities_db=places_db)).get("/").status_code == 404
    monkeypatch.setenv("TK_FRONTEND", "1")
    r = TestClient(create_app(ephe.parent, fake_testi, cities_db=places_db)).get("/")
    assert r.status_code == 200 and "<html" in r.text.lower()
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]


def test_rate_limit_dimentica_gli_ip():
    rl = RateLimiter(30)
    rl.allow("1.2.3.4", 0.0)
    rl.pulisci(30.0)
    assert rl.ip_in_memoria() == 1
    rl.pulisci(61.0)
    assert rl.ip_in_memoria() == 0
    rl.allow("5.6.7.8", 100.0)
    rl.allow("9.9.9.9", 200.0)  # passato piu' di un minuto: la richiesta stessa fa pulizia
    assert rl.ip_in_memoria() == 1


def test_avvio_e_arresto_con_pulizia(ephe, places_db, fake_testi):
    with TestClient(create_app(ephe.parent, fake_testi, cities_db=places_db)) as c:
        assert c.get("/api/citta?q=rom").status_code == 200


def test_caratteri_con_tipo_woff2(ephe, places_db, fake_testi, monkeypatch):
    monkeypatch.setenv("TK_FRONTEND", "1")
    r = TestClient(create_app(ephe.parent, fake_testi, cities_db=places_db)).get("/fonts/instrument-sans-var.woff2")
    assert r.status_code == 200 and r.headers["content-type"] == "font/woff2"


def test_cache_control(ephe, places_db, fake_testi, monkeypatch):
    monkeypatch.setenv("TK_FRONTEND", "1")
    c = TestClient(create_app(ephe.parent, fake_testi, cities_db=places_db))
    assert c.get("/app.js").headers["cache-control"] == "no-cache"
    assert c.get("/").headers["cache-control"] == "no-cache"
    assert c.get("/api/citta", params={"q": "ro"}).headers["cache-control"] == "no-store"


def test_limiti_separati_ricerche_e_calcoli(client):
    h = {"X-Real-IP": "6.6.6.6"}
    body = {"data": "1970-07-15", "ora": "10:00", "citta_id": 3169070, "scostamento_utc": None, "nome": None}
    for _ in range(60):
        assert client.get("/api/citta?q=rom", headers=h).status_code == 200
    codes = [client.post("/api/tema", json=body, headers=h).status_code for _ in range(31)]
    assert codes[:30] == [200] * 30 and codes[30] == 429
    assert client.get("/api/citta?q=rom", headers=h).status_code == 200


def test_icone_e_anteprima(ephe, places_db, fake_testi, monkeypatch):
    monkeypatch.setenv("TK_FRONTEND", "1")
    c = TestClient(create_app(ephe.parent, fake_testi, cities_db=places_db))
    attesi = {
        "/anteprima.png": "image/png",
        "/apple-touch-icon.png": "image/png",
        "/icon.svg": "image/svg+xml",
        "/favicon.ico": "image/vnd.microsoft.icon",
    }
    for percorso, tipo in attesi.items():
        r = c.get(percorso)
        assert r.status_code == 200 and r.headers["content-type"].startswith(tipo), percorso
    pagina = c.get("/").text
    assert 'property="og:image" content="https://' in pagina and 'name="twitter:card"' in pagina


def test_pagina_non_trovata(ephe, places_db, fake_testi, monkeypatch):
    monkeypatch.setenv("TK_FRONTEND", "1")
    c = TestClient(create_app(ephe.parent, fake_testi, cities_db=places_db))
    r = c.get("/una/pagina/che/non/esiste")
    assert r.status_code == 404 and r.headers["content-type"].startswith("text/html")
    assert "Questa pagina non c'è" in r.text and "content-security-policy" in r.headers
    assert c.get("/api/citta?q=rom").status_code == 200
