"""Le pagine di approfondimento devono corrispondere ai testi: se cambi backend/testi, rigenerale con
python backend/scripts/build_pagine.py"""
import json
import re
from html import unescape
from pathlib import Path

from app.chart import SIGNS
from app.readings import NAMES, REQUIRED_FILES
from scripts.build_pagine import NAMES as NOMI_PAGINE
from scripts.build_pagine import PAGINE, SIGNS as SEGNI_PAGINE
from scripts.build_pagine import _altre, genera

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"
TESTI = ROOT / "backend" / "testi"


def test_costanti_uguali_all_app():
    assert SEGNI_PAGINE == SIGNS
    assert NOMI_PAGINE == {k: v for k, v in NAMES.items() if k in NOMI_PAGINE}


def test_una_pagina_per_ogni_file_di_testi():
    assert sorted(p["file"] for p in PAGINE) == sorted(REQUIRED_FILES)


def test_pagine_aggiornate():
    for rel, contenuto in genera(TESTI).items():
        su_disco = (FRONTEND / rel).read_text(encoding="utf-8")
        assert su_disco == contenuto, f"{rel} non corrisponde ai testi: esegui python backend/scripts/build_pagine.py"


def test_ogni_testo_compare_nella_sua_pagina():
    for p in PAGINE:
        html = unescape((FRONTEND / p["slug"] / "index.html").read_text(encoding="utf-8"))
        dati = json.loads((TESTI / f"{p['file']}.json").read_text(encoding="utf-8"))
        for sezione, testi in dati.items():
            if sezione == "titolo":
                continue
            for testo in testi.values():
                assert testo in html


def test_testa_della_pagina():
    for p in PAGINE:
        html = (FRONTEND / p["slug"] / "index.html").read_text(encoding="utf-8")
        assert f'<link rel="canonical" href="https://temakarmico.com/{p["slug"]}/">' in html
        assert len(p["titolo"]) <= 60
        assert 70 <= len(p["descrizione"]) <= 160
        assert html.count("<h1>") == 1
        dati_strutturati = re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S).group(1)
        json.loads(dati_strutturati)


def test_home_collega_tutte_le_pagine():
    home = (FRONTEND / "index.html").read_text(encoding="utf-8")
    assert _altre(None) in home
    assert '<link rel="canonical" href="https://temakarmico.com/">' in home
    json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', home, re.S).group(1))


def test_sitemap_e_robots():
    sitemap = (FRONTEND / "sitemap.xml").read_text(encoding="utf-8")
    indirizzi = re.findall(r"<loc>(.*?)</loc>", sitemap)
    assert indirizzi == ["https://temakarmico.com/"] + [f"https://temakarmico.com/{p['slug']}/" for p in PAGINE]
    robots = (FRONTEND / "robots.txt").read_text(encoding="utf-8")
    assert "Sitemap: https://temakarmico.com/sitemap.xml" in robots
