# Tema astrale karmico — piano di sviluppo

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Sito pubblico in italiano che, da data, ora e luogo di nascita, calcola con la Swiss Ephemeris il tema karmico e restituisce ruota SVG + lettura completa.

**Architecture:** Backend FastAPI (Python) con quattro moduli puri (fuso orario, città, effemeridi, assemblaggio del tema) più un caricatore di testi interpretativi in JSON; frontend statico HTML/CSS/JS senza framework che chiama `GET /api/citta` e `POST /api/tema`. In produzione Nginx serve il frontend e fa da proxy verso uvicorn.

**Tech Stack:** Python 3.11+, FastAPI, uvicorn, pyswisseph, sqlite3 (stdlib), zoneinfo (stdlib) + tzdata, pytest, httpx; HTML/CSS/JS vanilla; Nginx + systemd.

**Spec:** `docs/2026-12-18-tema-karmico-design.md` (leggerlo insieme a questo piano).

## Global Constraints

- Lingua di interfaccia e testi: **italiano**.
- Intervallo date ammesso: **1900–2100** (estremi inclusi).
- Nodo: **True Node**; Nodo Sud = Nord + 180°. Lilith: **Mean Apogee**.
- Case: **Placidus**; se |latitudine| > **66°** → **Porfirio**, con avviso.
- Aspetti: solo **congiunzione e opposizione** dei pianeti (Sole…Plutone) al Nodo Nord, orbe **6°**.
- Ora sconosciuta: calcolo a **12:00 locali**, nessuna casa/Ascendente/XII casa, avviso.
- Avviso automatico per nascite con fuso `Europe/Rome` negli anni **1940–1946**.
- Testi originali, **80–150 parole** ciascuno, in file JSON separati dal codice.
- Nessun salvataggio dei dati di nascita; uvicorn senza access log; Nginx con IP anonimizzato (ultimo ottetto a 0), log tenuti **7 giorni**.
- Limite **30 richieste/min per IP** sugli endpoint `/api/*`.
- Nessun cookie, nessuna statistica.
- Licenza del progetto **AGPL-3.0**; link al sorgente e attribuzioni (Swiss Ephemeris, GeoNames CC-BY 4.0) nel piè di pagina.
- Nota in pagina: la lettura è simbolica, non scientifica.

## Review Focus

1. **Città omonime** (es. "San Giorgio", "Valencia"): ogni risultato deve mostrare regione e nazione per distinguerle. → test in Task 2.
2. **Gradi vicino alla fine del segno** (29,9999°): la formattazione non deve arrotondare a "30°00'" né cambiare segno. → test in Task 4.
3. **Cuspidi a cavallo di 0° Ariete** (cuspide XII a 350°, cuspide I a 10°): un punto a 355° o a 5° è in XII casa. → test in Task 4.
4. **Data impossibile o fuori intervallo** (31 febbraio, 1899, città inesistente): errore 422/404 con messaggio italiano, mai 500. → test in Task 10.
5. **Link condiviso con parametri rovinati o città non più valida**: la pagina mostra il modulo precompilato con un messaggio di errore, non una pagina vuota. → verifica in Task 11.

---

## Struttura dei file

```
tema-karmico/
  LICENSE                     AGPL-3.0
  README.md                   avvio locale, ricostruzione dati, deploy
  pyproject.toml
  backend/
    app/
      __init__.py
      timeconv.py             ora locale → UTC, avvisi fuso
      places.py               ricerca città su SQLite
      ephem.py                posizioni e case con pyswisseph
      chart.py                assemblaggio del tema (case, aspetti, XII, retrogradi)
      readings.py             caricamento e risoluzione testi
      ratelimit.py            limite richieste per IP
      main.py                 FastAPI: rotte e validazione
    scripts/
      build_cities.py         GeoNames → data/cities.sqlite
      fetch_ephe.py           scarica i file .se1
    data/                     (ignorati da git tranne README) cities.sqlite, ephe/*.se1
    testi/                    nodo_nord.json nodo_sud.json saturno.json plutone.json
                              chirone.json lilith.json dodicesima.json
                              retrogradi.json aspetti_nodi.json
    tests/
      fixtures/geonames_sample.txt, admin1_sample.txt
      test_timeconv.py test_places.py test_ephem.py test_chart.py
      test_readings.py test_testi.py test_api.py
  frontend/
    index.html  privacy.html  style.css  app.js  wheel.js
  deploy/
    nginx.conf  tema-karmico.service  logrotate.conf
```

Chiavi condivise (usate da `chart.py`, `readings.py`, testi e frontend):

- `SIGNS = ["ariete","toro","gemelli","cancro","leone","vergine","bilancia","scorpione","sagittario","capricorno","acquario","pesci"]`
- Pianeti: `"sole","luna","mercurio","venere","marte","giove","saturno","urano","nettuno","plutone"`
- Punti karmici: `"nodo_nord","nodo_sud","saturno","plutone","chirone","lilith"`

---

### Task 1: Scaffold e conversione ora locale → UTC

**Files:**
- Create: `pyproject.toml`, `LICENSE`, `.gitignore`, `backend/app/__init__.py`, `backend/app/timeconv.py`
- Test: `backend/tests/test_timeconv.py`

**Interfaces:**
- Produces:
  ```python
  @dataclass(frozen=True)
  class UtcResult:
      utc: datetime            # tz-aware, UTC
      offset_hours: float      # es. 2.0
      is_dst: bool
      time_unknown: bool
      warnings: list[str]      # codici: "ora_sconosciuta","ora_ambigua","ora_inesistente","italia_1940_1946","fuso_manuale"
  def local_to_utc(d: date, t: time | None, tz_name: str, offset_override: float | None = None) -> UtcResult
  ```

- [x] **Step 1:** `git init` in `tema-karmico/`; `pyproject.toml` con dipendenze `fastapi`, `uvicorn`, `pyswisseph`, `tzdata`, dev `pytest`, `httpx`; `pytest` configurato con `pythonpath = ["backend"]`, `testpaths = ["backend/tests"]`. `LICENSE` = testo AGPL-3.0. `.gitignore`: `backend/data/*` tranne `backend/data/README.md`, `.venv/`, `__pycache__/`.
- [x] **Step 2: Test che falliscono** in `test_timeconv.py`:
  ```python
  def test_rome_summer_1970_is_dst():
      r = local_to_utc(date(1970,7,15), time(10,0), "Europe/Rome")
      assert r.utc == datetime(1970,7,15,8,0,tzinfo=timezone.utc) and r.offset_hours == 2.0 and r.is_dst
  def test_rome_winter_1970():
      r = local_to_utc(date(1970,1,15), time(10,0), "Europe/Rome")
      assert r.offset_hours == 1.0 and not r.is_dst
  def test_rome_summer_1960_no_dst():
      assert local_to_utc(date(1960,7,15), time(10,0), "Europe/Rome").offset_hours == 1.0
  def test_unknown_time_uses_noon():
      r = local_to_utc(date(1980,5,1), None, "Europe/Rome")
      assert r.time_unknown and r.utc.hour == 10 and "ora_sconosciuta" in r.warnings
  def test_ambiguous_time_first_occurrence():
      r = local_to_utc(date(2023,10,29), time(2,30), "Europe/Rome")
      assert r.offset_hours == 2.0 and "ora_ambigua" in r.warnings
  def test_nonexistent_time_warns():
      assert "ora_inesistente" in local_to_utc(date(2023,3,26), time(2,30), "Europe/Rome").warnings
  def test_italy_1940s_warning():
      assert "italia_1940_1946" in local_to_utc(date(1944,6,1), time(9,0), "Europe/Rome").warnings
  def test_manual_override():
      r = local_to_utc(date(1944,6,1), time(9,0), "Europe/Rome", offset_override=2.0)
      assert r.utc.hour == 7 and r.offset_hours == 2.0 and "fuso_manuale" in r.warnings
  ```
- [x] **Step 3:** `pytest backend/tests/test_timeconv.py -v` → FAIL (modulo mancante).
- [x] **Step 4:** Implementa `local_to_utc` con `zoneinfo`. Ambigua: `fold=0` e confronto `utcoffset()` tra fold 0 e 1. Inesistente: conversione andata-ritorno UTC→locale che non restituisce la stessa ora da parete. `is_dst` = `dst() != timedelta(0)`. Con override: offset fisso, `is_dst=False`; l'avviso 1940–1946 non si emette.
- [x] **Step 5:** `pytest backend/tests/test_timeconv.py -v` → PASS.
- [x] **Step 6:** Commit `feat: conversione ora locale-UTC con avvisi`.

### Task 2: Città (GeoNames → SQLite, ricerca)

**Files:**
- Create: `backend/scripts/build_cities.py`, `backend/app/places.py`, `backend/data/README.md`
- Test: `backend/tests/test_places.py`, `backend/tests/fixtures/geonames_sample.txt`, `backend/tests/fixtures/admin1_sample.txt`

**Interfaces:**
- Produces:
  ```python
  # scripts/build_cities.py
  def build(cities_txt: Path, admin1_txt: Path, out_db: Path) -> int   # righe inserite
  # app/places.py
  @dataclass(frozen=True)
  class City: id: int; name: str; region: str; country: str; lat: float; lon: float; tz: str
  def normalize(s: str) -> str          # minuscole, senza accenti, apostrofi e trattini → spazio
  class Places:
      def __init__(self, db_path: Path): ...
      def search(self, q: str, limit: int = 10) -> list[City]
      def get(self, city_id: int) -> City | None
  ```

- [x] **Step 1:** Fixture: ~10 righe nel formato `cities1000.txt` di GeoNames (Roma 3169070, Milano 3173435, Forlì 3176746, Tromsø 3133880, due "San Giorgio" in regioni diverse, una "Valencia" in Spagna e una in Venezuela) e le relative righe `admin1CodesASCII.txt`.
- [x] **Step 2: Test che falliscono:**
  ```python
  def test_search_prefix_ranked_by_population(places): assert places.search("rom")[0].id == 3169070
  def test_search_ignores_accents(places): assert places.search("forli")[0].name == "Forlì"
  def test_search_alternate_names(places): assert any(c.id == 3169070 for c in places.search("rome"))
  def test_homonyms_carry_region_and_country(places):   # Review Focus 1
      r = places.search("san giorgio"); assert len(r) == 2 and r[0].region != r[1].region and all(c.country for c in r)
  def test_get_unknown_returns_none(places): assert places.get(999999999) is None
  def test_short_query_returns_empty(places): assert places.search("r") == []
  ```
  (fixture `places` = `build(...)` in `tmp_path` + `Places(db)`).
- [x] **Step 3:** `pytest backend/tests/test_places.py -v` → FAIL.
- [x] **Step 4:** `build`: tabella `cities(id, name, region, country, lat, lon, tz, population)` + tabella `names(city_id, norm)` con `name`, `asciiname` e ogni voce di `alternatenames` normalizzata; indice su `names.norm`. `region` = nome admin1 da `admin1CodesASCII.txt` (chiave `CC.code`); `country` = codice ISO2. `search`: meno di 2 caratteri → `[]`; `norm LIKE q%`, `DISTINCT` per città, ordine per popolazione decrescente. Connessione in sola lettura (`?mode=ro`, `check_same_thread=False`). `build_cities.py` eseguibile da riga di comando: `python backend/scripts/build_cities.py <cities1000.txt> <admin1CodesASCII.txt> backend/data/cities.sqlite`. `data/README.md` spiega da dove scaricare i due file (download.geonames.org/export/dump/).
- [x] **Step 5:** `pytest backend/tests/test_places.py -v` → PASS.
- [x] **Step 6:** Commit `feat: ricerca città da GeoNames`.

### Task 3: Effemeridi e case

**Files:**
- Create: `backend/app/ephem.py`, `backend/scripts/fetch_ephe.py`
- Test: `backend/tests/test_ephem.py`

**Interfaces:**
- Consumes: `UtcResult.utc` (Task 1).
- Produces:
  ```python
  BODIES: dict[str, int]   # "sole".."plutone", "nodo_nord"(TRUE_NODE), "chirone"(CHIRON), "lilith"(MEAN_APOG)
  @dataclass(frozen=True)
  class BodyPos: lon: float; speed: float          # gradi eclittici 0–360, gradi/giorno
  @dataclass(frozen=True)
  class Houses: cusps: list[float]; asc: float; mc: float; system: str   # cusps[0] = casa I; system "placidus"|"porfirio"
  def init_ephe(path: Path) -> None                # swe.set_ephe_path; errore chiaro se mancano i .se1
  def julian_day(utc: datetime) -> float
  def positions(jd: float) -> dict[str, BodyPos]   # usa FLG_SWIEPH | FLG_SPEED
  def houses(jd: float, lat: float, lon: float) -> Houses
  ```

- [x] **Step 1:** `fetch_ephe.py` scarica `sepl_18.se1`, `semo_18.se1`, `seas_18.se1` dal repository ufficiale Swiss Ephemeris in `backend/data/ephe/`. Eseguirlo.
- [x] **Step 2: Test che falliscono** (`jd` di 2000-01-01 12:00 UTC):
  ```python
  def test_sun_j2000(): assert abs(positions(J2000)["sole"].lon - 280.37) < 0.02
  def test_pluto_j2000_sagittarius(): assert 250.5 < positions(J2000)["plutone"].lon < 252.5
  def test_true_node_near_mean(): assert abs(positions(J2000)["nodo_nord"].lon - 125.04) < 2.0
  def test_chiron_available(): assert 0 <= positions(J2000)["chirone"].lon < 360
  def test_houses_rome_placidus():
      h = houses(J2000, 41.89, 12.48); assert h.system == "placidus" and len(h.cusps) == 12 and h.cusps[0] == h.asc
  def test_houses_tromso_porphyry():
      assert houses(J2000, 69.65, 18.96).system == "porfirio"
  def test_missing_ephe_raises(tmp_path):
      with pytest.raises(RuntimeError, match="seas_18.se1"): init_ephe(tmp_path)
  ```
- [x] **Step 3:** `pytest backend/tests/test_ephem.py -v` → FAIL.
- [x] **Step 4:** Implementa. `houses` usa `swe.houses_ex(jd, lat, lon, b"P")` se `abs(lat) <= 66`, altrimenti `b"O"`. `init_ephe` controlla che esistano i tre file.
- [x] **Step 5:** `pytest backend/tests/test_ephem.py -v` → PASS.
- [x] **Step 6:** Commit `feat: posizioni planetarie e case con Swiss Ephemeris`.

### Task 4: Assemblaggio del tema

**Files:**
- Create: `backend/app/chart.py`
- Test: `backend/tests/test_chart.py`

**Interfaces:**
- Consumes: `UtcResult` (Task 1), `positions`, `houses`, `julian_day` (Task 3).
- Produces:
  ```python
  SIGNS: list[str]; PLANETS: list[str]; KARMIC: list[str]   # vedi "Chiavi condivise"
  def sign_of(lon: float) -> str
  def format_degree(lon: float) -> str            # gradi nel segno, "29°59'"; mai "30°00'"
  def find_node_aspects(pos: dict[str, BodyPos], orb: float = 6.0) -> list[NodeAspect]   # solo PLANETS presenti in pos, in ordine PLANETS
  def house_of(lon: float, cusps: list[float]) -> int   # 1–12, gestisce il passaggio per 0°
  @dataclass(frozen=True)
  class Point: key: str; lon: float; sign: str; degree: str; house: int | None; retro: bool
  @dataclass(frozen=True)
  class NodeAspect: planet: str; node: str          # node "nodo_nord" (congiunzione) | "nodo_sud" (opposizione al Nord)
  @dataclass(frozen=True)
  class Chart:
      utc: UtcResult; house_system: str | None; cusps: list[float] | None; asc: float | None
      karmic: list[Point]            # ordine KARMIC
      summary: dict[str, str | None] # {"sole": segno, "luna": segno, "ascendente": segno|None}
      retrograde: list[str]          # pianeti da mercurio a plutone con speed < 0
      twelfth: dict | None           # {"sign": segno cuspide XII, "planets": [chiavi in XII]}
      node_aspects: list[NodeAspect]
      wheel_points: list[Point]      # karmic + sole + luna, per la ruota
      warnings: list[str]            # da UtcResult + "case_porfirio" se system == "porfirio"
  def build_chart(utc: UtcResult, lat: float, lon: float) -> Chart
  ```

- [x] **Step 1: Test che falliscono:**
  ```python
  def test_sign_of(): assert sign_of(0) == "ariete" and sign_of(359.99) == "pesci" and sign_of(30) == "toro"
  def test_format_degree_never_rounds_to_30():     # Review Focus 2
      assert format_degree(29.9999) == "29°59'" and format_degree(45.5) == "15°30'"
  def test_house_of_wraps_zero_aries():           # Review Focus 3
      cusps = [10,40,70,100,130,160,190,220,250,280,310,350]
      assert house_of(355, cusps) == 12 and house_of(5, cusps) == 12 and house_of(10, cusps) == 1
  def test_south_node_opposite(chart_rome):
      n, s = chart_rome.karmic[0], chart_rome.karmic[1]; assert abs((s.lon - n.lon) % 360 - 180) < 1e-9
  def test_unknown_time_has_no_houses():
      c = build_chart(local_to_utc(date(1980,5,1), None, "Europe/Rome"), 41.89, 12.48)
      assert c.cusps is None and c.twelfth is None and c.summary["ascendente"] is None and all(p.house is None for p in c.karmic)
  def test_node_aspect_orb():  # funzione pubblica find_node_aspects(pos: dict[str, BodyPos], orb: float = 6.0) -> list[NodeAspect]
      pos = {"nodo_nord": BodyPos(120, -0.05), "sole": BodyPos(125, 1), "luna": BodyPos(302, 13), "marte": BodyPos(128, 0.5)}
      assert find_node_aspects(pos) == [NodeAspect("sole", "nodo_nord"), NodeAspect("luna", "nodo_sud")]
  def test_porphyry_warning():
      c = build_chart(local_to_utc(date(1990,1,1), time(12,0), "Europe/Oslo"), 69.65, 18.96)
      assert "case_porfirio" in c.warnings
  ```
  (`chart_rome` = 1970-07-15 10:00 Europe/Rome, Roma.) Scrivere `test_node_aspect_orb` con valori sintetici `BodyPos` e asserzioni esplicite sui tre casi sopra.
- [x] **Step 2:** `pytest backend/tests/test_chart.py -v` → FAIL.
- [x] **Step 3:** Implementa. `format_degree`: troncamento ai minuti (non arrotondamento). Retrogradazione dei nodi: `speed < 0` del True Node, uguale per il Sud. Con ora sconosciuta: niente chiamata a `houses`, `house=None` ovunque.
- [x] **Step 4:** `pytest backend/tests/test_chart.py -v` → PASS.
- [x] **Step 5:** Commit `feat: assemblaggio del tema karmico`.

### Task 5: Caricamento e validazione dei testi

**Files:**
- Create: `backend/app/readings.py`
- Test: `backend/tests/test_readings.py`, `backend/tests/test_testi.py`

**Interfaces:**
- Consumes: `Chart`, `SIGNS`, `PLANETS` (Task 4).
- Produces:
  ```python
  # Schemi dei file in backend/testi/:
  #  nodo_nord, nodo_sud, saturno, plutone, chirone, lilith:
  #     {"titolo": str, "segni": {segno: testo}, "case": {"1".."12": testo}}
  #  dodicesima:   {"titolo": str, "segni": {segno: testo}}
  #  retrogradi:   {"titolo": str, "pianeti": {mercurio..plutone: testo}}   # 8 chiavi
  #  aspetti_nodi: {"titolo": str, "pianeti": {sole..plutone: testo}}       # 10 chiavi
  REQUIRED_FILES: dict[str, dict[str, list[str]]]   # nome file → {sezione: chiavi richieste}
  def validate_file(path: Path) -> list[str]        # errori: chiavi mancanti, testi vuoti, parole fuori 80–150
  @dataclass(frozen=True)
  class Section: key: str; title: str; position: str; paragraphs: list[str]
  class Readings:
      def __init__(self, testi_dir: Path): ...
      def resolve(self, chart: Chart) -> list[Section]
  ```
  Ordine delle sezioni: nodo_nord, nodo_sud, saturno, plutone, chirone, lilith, dodicesima (se c'è), retrogradi (se ce ne sono, un paragrafo per pianeta), aspetti_nodi (se ce ne sono). Per i punti karmici: paragrafo del segno + paragrafo della casa (se nota). `position` per esempio "Capricorno 12°04' · Casa IV · retrogrado".

- [x] **Step 1: Test che falliscono** in `test_readings.py`, con una cartella di testi finti in `tmp_path` generata dal test (ogni testo = 100 parole "lorem"):
  ```python
  def test_resolve_order_and_positions(fake_testi, chart_rome):
      s = Readings(fake_testi).resolve(chart_rome)
      assert [x.key for x in s][:6] == ["nodo_nord","nodo_sud","saturno","plutone","chirone","lilith"]
      assert len(s[0].paragraphs) == 2 and "Casa" in s[0].position
  def test_resolve_unknown_time_one_paragraph(fake_testi, chart_no_time):
      s = Readings(fake_testi).resolve(chart_no_time); assert len(s[0].paragraphs) == 1 and all(x.key != "dodicesima" for x in s)
  def test_validate_reports_missing_and_length(tmp_path):
      # nodo_nord.json completo tranne: segni["pesci"] assente, case["3"] di 20 parole
      errs = validate_file(write_nodo_nord_with_defects(tmp_path))
      assert len(errs) == 2 and any("pesci" in e for e in errs) and any("3" in e and "20" in e for e in errs)
  ```
  `test_testi.py`, parametrizzato sui 9 file di `REQUIRED_FILES`, sui file reali:
  ```python
  @pytest.mark.parametrize("name", sorted(REQUIRED_FILES))
  def test_testo_completo(name): assert validate_file(TESTI / f"{name}.json") == []
  ```
- [x] **Step 2:** `pytest backend/tests/test_readings.py -v` → FAIL.
- [x] **Step 3:** Implementa `readings.py`. Conteggio parole: `len(text.split())`.
- [x] **Step 4:** `pytest backend/tests/test_readings.py -v` → PASS (`test_testi.py` fallisce finché i Task 6–9 non sono fatti: atteso).
- [x] **Step 5:** Commit `feat: caricamento e validazione dei testi`.

### Task 6–9: Testi interpretativi

Un task per gruppo di file. Regole comuni (da spec):
- Testi **originali**: non copiare né parafrasare libri o siti di astrologia.
- 80–150 parole; italiano semplice, seconda persona ("tu"); tono caldo, non fatalista, niente previsioni di eventi, niente consigli medici o finanziari.
- Nodo Nord = direzione di crescita; Nodo Sud = talenti e abitudini del passato a cui si tende a tornare, letto come polo opposto; Saturno = maestro/lezioni; Plutone = trasformazione profonda; Chirone = ferita che diventa dono; Lilith = parte istintiva rimossa; XII casa = inconscio, ciò che resta irrisolto; retrogradi = temi da rivedere; congiunzione al Nodo Nord = energia del pianeta da sviluppare, opposizione (cioè sul Nodo Sud) = energia già nota da integrare.
- Il `titolo` di ciascun file è il nome della sezione mostrata in pagina (es. "Nodo Nord — la tua direzione").

Ogni task ha gli stessi passi:
- [x] Scrivi i file del gruppo in `backend/testi/`.
- [x] `pytest backend/tests/test_testi.py -k "<nomi>" -v` → PASS.
- [x] Commit `content: testi <gruppo>`.

| Task | File | Testi |
|---|---|---|
| 6 | `nodo_nord.json`, `nodo_sud.json` | 48 |
| 7 | `saturno.json`, `plutone.json` | 48 |
| 8 | `chirone.json`, `lilith.json` | 48 |
| 9 | `dodicesima.json`, `retrogradi.json`, `aspetti_nodi.json` | 30 |

Alla fine del Task 9: `pytest backend/tests/test_testi.py -v` → 9 PASS.

### Task 10: API FastAPI

**Files:**
- Create: `backend/app/ratelimit.py`, `backend/app/main.py`
- Test: `backend/tests/test_api.py`

**Interfaces:**
- Consumes: `Places` (Task 2), `init_ephe` (Task 3), `local_to_utc` (Task 1), `build_chart` (Task 4), `Readings` (Task 5).
- Produces (contratto per il frontend):
  - `GET /api/citta?q=<testo>` → `200 [{"id", "nome", "regione", "nazione", "lat", "lon", "fuso"}]` (max 10).
  - `POST /api/tema`, corpo: `{"data": "YYYY-MM-DD", "ora": "HH:MM" | null, "citta_id": int, "scostamento_utc": float | null, "nome": str | null}`
    → `200 {"nome", "luogo": {"nome","regione","nazione","lat","lon"}, "fuso": {"offset": float, "ora_legale": bool, "manuale": bool}, "avvisi": [{"codice", "messaggio"}], "sintesi": {"sole","luna","ascendente"}, "ruota": {"cuspidi": [12 float] | null, "asc": float | null, "sistema": str | null, "punti": [{"chiave","lon","segno","grado","casa","retro"}]}, "sezioni": [{"chiave","titolo","posizione","paragrafi"}]}`
  - Errori: `422 {"errore": "<messaggio in italiano>"}` per data non valida o fuori 1900–2100, ora non valida, `scostamento_utc` fuori −12…+14; `404 {"errore": "Città non trovata"}`; `429 {"errore": "Troppe richieste, riprova tra un minuto"}`.
  - `AVVISI_IT: dict[str, str]` in `main.py`: messaggio italiano per ogni codice di avviso (`ora_sconosciuta`, `ora_ambigua`, `ora_inesistente`, `italia_1940_1946`, `fuso_manuale`, `case_porfirio`).
  - `create_app(data_dir: Path, testi_dir: Path) -> FastAPI`; `app = create_app(...)` con percorsi da variabili d'ambiente `TK_DATA_DIR`, `TK_TESTI_DIR` (default `backend/data`, `backend/testi`).
  - `class RateLimiter: def __init__(self, per_minute: int = 30); def allow(self, key: str, now: float) -> bool`; chiave = header `X-Real-IP` se presente, altrimenti IP del client.

- [x] **Step 1: Test che falliscono** (`TestClient`; `cities.sqlite` dalla fixture del Task 2, effemeridi reali, testi finti del Task 5):
  ```python
  def test_citta(client): assert client.get("/api/citta?q=rom").json()[0]["nome"] == "Roma"
  def test_tema_ok(client):
      r = client.post("/api/tema", json={"data":"1970-07-15","ora":"10:00","citta_id":3169070,"scostamento_utc":None,"nome":None})
      j = r.json(); assert r.status_code == 200 and j["fuso"]["offset"] == 2.0 and len(j["ruota"]["cuspidi"]) == 12 and j["sezioni"][0]["chiave"] == "nodo_nord"
  @pytest.mark.parametrize("data", ["1970-02-31", "1899-12-31", "2101-01-01", "ieri"])   # Review Focus 4
  def test_tema_data_invalida(client, data):
      r = client.post("/api/tema", json={"data":data,"ora":"10:00","citta_id":3169070}); assert r.status_code == 422 and "errore" in r.json()
  def test_tema_citta_inesistente(client):
      assert client.post("/api/tema", json={"data":"1970-07-15","ora":"10:00","citta_id":1}).status_code == 404
  def test_avviso_tradotto(client):
      j = client.post("/api/tema", json={"data":"1944-06-01","ora":"09:00","citta_id":3169070}).json()
      assert any(a["codice"] == "italia_1940_1946" and a["messaggio"] for a in j["avvisi"])
  def test_rate_limit():
      rl = RateLimiter(30); assert all(rl.allow("1.2.3.4", 0) for _ in range(30)) and not rl.allow("1.2.3.4", 1) and rl.allow("1.2.3.4", 61)
  ```
- [x] **Step 2:** `pytest backend/tests/test_api.py -v` → FAIL.
- [x] **Step 3:** Implementa. I dati di nascita non vanno mai nei log: nessun `print`/`logging` del corpo della richiesta. Un gestore di eccezioni per `RequestValidationError` restituisce `422 {"errore": ...}` in italiano. In sviluppo (`TK_DEV=1`) monta `frontend/` come statico su `/`.
- [x] **Step 4:** `pytest -v` → tutti PASS.
- [x] **Step 5:** Commit `feat: API tema e città`.

### Task 11: Frontend — modulo, risultato, link condiviso

**Files:**
- Create: `frontend/index.html`, `frontend/style.css`, `frontend/app.js`

**Interfaces:**
- Consumes: contratto API del Task 10; `renderWheel` (Task 12; fino ad allora la ruota è un segnaposto vuoto).
- Produces: hash dell'URL `#d=YYYY-MM-DD&o=HH:MM|x&c=<citta_id>&u=<scostamento|vuoto>&n=<nome codificato>` (`o=x` = ora sconosciuta).

- [x] **Step 1:** `index.html`: introduzione fissa (cos'è il tema karmico, 2–3 paragrafi originali) con nota "lettura simbolica, non scientifica"; modulo con nome facoltativo, data (`type=date`, min 1900-01-01, max 2100-12-31), ora (`type=time`) con casella "Non conosco l'ora", città con autocompletamento, sezione "Opzioni avanzate" (`<details>`) con scostamento da UTC; area risultato (sintesi, `<svg id="ruota">`, avvisi, sezioni); piè di pagina con link al sorgente (`SOURCE_URL` costante in `app.js`, segnaposto fino al deploy), attribuzioni Swiss Ephemeris e GeoNames (CC-BY 4.0), link a `privacy.html`.
- [x] **Step 2:** `app.js`: autocompletamento con debounce di 250 ms, almeno 2 caratteri, ogni voce "Nome, Regione (NAZ)", navigazione da tastiera; invio → `POST /api/tema` → rendering; aggiorna l'hash. All'apertura con hash: precompila il modulo e ricalcola; se i parametri non sono validi o l'API risponde 404/422, mostra il modulo precompilato con il messaggio di errore (Review Focus 5). Pulsanti "Copia link" (`navigator.clipboard`) e "Stampa / salva PDF" (`window.print()`).
- [x] **Step 3:** `style.css`: sobrio, leggibile, utilizzabile da telefono (fino a 360 px di larghezza); `@media print` che nasconde modulo e pulsanti.
- [x] **Step 4: Verifica nel browser** con `TK_DEV=1 uvicorn app.main:app --app-dir backend`: tema per Roma 15/07/1970 10:00; ora sconosciuta; link copiato e riaperto in una nuova scheda; hash con `c=1` → messaggio "Città non trovata" e modulo visibile; larghezza 375 px.
- [x] **Step 5:** Commit `feat: interfaccia del tema karmico`.

### Task 12: Ruota SVG e pagina privacy

**Files:**
- Create: `frontend/wheel.js`, `frontend/privacy.html`
- Modify: `frontend/index.html` (includere `wheel.js`), `frontend/app.js` (chiamare `renderWheel`)

**Interfaces:**
- Produces: `renderWheel(svg: SVGElement, ruota: object): void` — `ruota` è il campo omonimo della risposta API.

- [x] **Step 1:** `wheel.js`: cerchio dello zodiaco con i 12 segni (simboli Unicode ♈…♓), Ascendente a sinistra (ore 9) e senso antiorario; linee delle 12 cuspidi con numeri delle case se `cuspidi` non è null, altrimenti zodiaco con 0° Ariete a sinistra e nessuna casa; un simbolo per ogni punto (☊ nodo nord, ☋ nodo sud, ♄, ♇, ⚷, ⚸ Lilith, ☉, ☽) con piccola "R" se retrogrado; punti a meno di 5° l'uno dall'altro spostati su raggi diversi per non sovrapporsi; `<title>` su ogni simbolo con nome, segno e grado.
- [x] **Step 2:** `privacy.html`: titolare (segnaposto da completare al deploy), dati elaborati (data, ora, luogo e nome solo per il calcolo, non salvati), log del server con IP anonimizzato tenuti 7 giorni, nessun cookie né statistica, diritti dell'interessato.
- [x] **Step 3: Verifica nel browser:** ruota corretta per il caso Roma 1970 (Ascendente a sinistra, simboli leggibili, nessuna sovrapposizione), per l'ora sconosciuta (nessuna casa) e in anteprima di stampa.
- [x] **Step 4:** Commit `feat: ruota zodiacale e informativa privacy`.

### Task 13: File di deploy, README e controllo di riferimento

**Files:**
- Create: `deploy/nginx.conf`, `deploy/tema-karmico.service`, `deploy/logrotate.conf`, `README.md`
- Test: `backend/tests/test_reference.py`

- [x] **Step 1: Controllo di riferimento.** Calcola con l'app e confronta con Astrodienst (astro.com, carta natale) tre casi: una nascita a Roma il 15/07/1970 alle 10:00, una a Milano nel 1985 in ora legale, una a Tromsø. Per ognuno, registra in `test_reference.py` le posizioni di Astrodienst per Nodo vero, Saturno, Chirone, Lilith media e Ascendente, con tolleranza di 0,1° (Ascendente: 0,2°). Se qualcosa non coincide, trova la causa prima di continuare.
- [x] **Step 2:** `pytest -v` → tutti PASS.
- [x] **Step 3:** `deploy/nginx.conf`: `server_name` segnaposto; serve `frontend/` come statico; `location /api/` → `proxy_pass http://127.0.0.1:8000` con `X-Real-IP`; `log_format` con IP anonimizzato tramite `map` (ultimo ottetto IPv4 a 0, IPv6 troncato a /48); blocchi per Let's Encrypt (certbot). `tema-karmico.service`: uvicorn `--host 127.0.0.1 --port 8000 --no-access-log`, `Restart=always`, utente dedicato senza privilegi. `logrotate.conf`: `rotate 7`, `daily`.
- [x] **Step 4:** `README.md`: avvio locale; come ricostruire `cities.sqlite` ed effemeridi; deploy su VPS in passi (utente, venv, servizio, Nginx, certbot, logrotate); dove modificare i testi (`backend/testi/`) e come verificarli (`pytest backend/tests/test_testi.py`); obbligo AGPL e dove impostare `SOURCE_URL`.
- [x] **Step 5:** Commit `chore: file di deploy e documentazione`.

> **Nota (21/12/2026):** Nginx, servizio systemd e logrotate sono stati fatti e poi sostituiti da Docker dietro il Traefik della VPS (commit `02a0940`, cartella `deploy/`). Il controllo di riferimento confronta l'app con calcoli indipendenti (Meeus), come spiega il README. Tutti i 119 test passano; il sito è su https://temakarmico.com.

La messa online sulla VPS (dominio, accesso, repository pubblico) è una fase successiva: servono i dettagli della VPS e del dominio dall'utente.
