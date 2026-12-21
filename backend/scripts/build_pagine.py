"""Genera le pagine di approfondimento (una per argomento) e sitemap.xml dai testi di backend/testi.

Le pagine sono file statici in frontend/<argomento>/index.html: Google le legge senza eseguire
JavaScript, mentre la lettura personale resta dopo il # e non arriva mai al server.
Dopo ogni modifica ai testi:  python backend/scripts/build_pagine.py
(test_pagine.py fallisce se le pagine non corrispondono più ai testi).
"""
import json
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# Copie di app.chart.SIGNS e app.readings.NAMES, così lo script gira anche senza le librerie del calcolo
# (test_pagine.py controlla che restino uguali).
SIGNS = [
    "ariete", "toro", "gemelli", "cancro", "leone", "vergine",
    "bilancia", "scorpione", "sagittario", "capricorno", "acquario", "pesci",
]
NAMES = {
    "sole": "Sole", "luna": "Luna", "mercurio": "Mercurio", "venere": "Venere",
    "marte": "Marte", "giove": "Giove", "saturno": "Saturno", "urano": "Urano",
    "nettuno": "Nettuno", "plutone": "Plutone",
}

SITO = "https://temakarmico.com"
SORGENTE = "https://github.com/mrottigni/tema-karmico"

ORDINALI = [
    "prima", "seconda", "terza", "quarta", "quinta", "sesta",
    "settima", "ottava", "nona", "decima", "undicesima", "dodicesima",
]
ROMANI = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"]

# Un argomento per file di testi. "nome" serve nei sottotitoli («Saturno in Ariete»), "articolo" nei titoli
# di sezione («Il Nodo Nord nei segni»). Le introduzioni sono scritte qui: i testi in backend/testi
# descrivono una posizione alla volta e non spiegano che cos'è il punto.
PAGINE = [
    {
        "file": "nodo_nord", "slug": "nodo-nord", "nome": "Nodo Nord", "articolo": "Il Nodo Nord",
        "titolo": "Nodo Nord nei segni e nelle case: significato karmico",
        "descrizione": "Il Nodo Nord nel tema natale: la direzione di crescita. Significato in Ariete, Toro e "
                       "in tutti i segni, e dalla prima alla dodicesima casa.",
        "intro": [
            "Il Nodo Nord è uno dei due punti in cui l'orbita della Luna incrocia il cammino apparente del Sole. "
            "Non è un corpo celeste ma un punto geometrico, e il suo opposto esatto è il Nodo Sud.",
            "Nella lettura karmica il Nodo Nord indica la direzione: le qualità che non vengono spontanee ma che "
            "la vita ti invita a sviluppare. Il segno descrive il modo, la casa il terreno in cui questa crescita "
            "si gioca.",
        ],
    },
    {
        "file": "nodo_sud", "slug": "nodo-sud", "nome": "Nodo Sud", "articolo": "Il Nodo Sud",
        "titolo": "Nodo Sud nei segni e nelle case: significato karmico",
        "descrizione": "Il Nodo Sud nel tema natale: ciò che porti con te. Significato in tutti i segni e "
                       "dalla prima alla dodicesima casa.",
        "intro": [
            "Il Nodo Sud è il punto opposto al Nodo Nord, dove l'orbita della Luna incrocia di nuovo il cammino "
            "apparente del Sole. I due nodi si leggono sempre insieme, come i due capi di uno stesso asse.",
            "Nella lettura karmica il Nodo Sud rappresenta ciò che è già familiare: talenti acquisiti, abitudini, "
            "il terreno sicuro a cui si torna volentieri. È una risorsa preziosa, a patto di non farne un rifugio "
            "che impedisce di andare verso il Nodo Nord.",
        ],
    },
    {
        "file": "saturno", "slug": "saturno", "nome": "Saturno", "articolo": "Saturno",
        "titolo": "Saturno nei segni e nelle case: significato karmico",
        "descrizione": "Saturno nel tema natale: il maestro interiore, i limiti e la maturità. Significato in "
                       "tutti i segni e dalla prima alla dodicesima casa.",
        "intro": [
            "Saturno impiega circa ventinove anni a percorrere tutto lo zodiaco e resta in ogni segno per circa "
            "due anni e mezzo. Per la tradizione è il pianeta del tempo, dei limiti e della responsabilità.",
            "Nella lettura karmica Saturno è il maestro interiore: indica dove la vita chiede pazienza, impegno e "
            "struttura, e dove le difficoltà, affrontate con calma, diventano solidità. Intorno ai ventinove anni "
            "torna nella posizione della nascita: è il cosiddetto ritorno di Saturno.",
        ],
    },
    {
        "file": "plutone", "slug": "plutone", "nome": "Plutone", "articolo": "Plutone",
        "titolo": "Plutone nei segni e nelle case: significato karmico",
        "descrizione": "Plutone nel tema natale: trasformazione e rinascita. Significato in tutti i segni e "
                       "dalla prima alla dodicesima casa.",
        "intro": [
            "Plutone è lentissimo: gli servono circa duecentoquarantotto anni per un giro completo, e in un segno "
            "può restare da una dozzina a una trentina d'anni. Per questo il suo segno è condiviso da un'intera "
            "generazione, mentre la casa è molto più personale.",
            "Nella lettura karmica Plutone parla di trasformazione profonda: ciò che deve finire perché qualcosa "
            "rinasca, il potere personale, le crisi che cambiano la direzione di una vita.",
        ],
    },
    {
        "file": "chirone", "slug": "chirone", "nome": "Chirone", "articolo": "Chirone",
        "titolo": "Chirone nei segni e nelle case: significato karmico",
        "descrizione": "Chirone nel tema natale: la ferita che diventa dono. Significato in tutti i segni e "
                       "dalla prima alla dodicesima casa.",
        "intro": [
            "Chirone è un piccolo corpo celeste scoperto nel 1977, con un'orbita che si allunga tra Saturno e "
            "Urano e un giro completo di circa cinquant'anni. Prende il nome dal centauro del mito, guaritore "
            "che non riusciva a guarire la propria ferita.",
            "Nella lettura karmica Chirone indica una sensibilità dolorosa, un punto fragile che spesso si porta "
            "da molto tempo, e insieme la capacità di comprendere e aiutare chi vive la stessa ferita.",
        ],
    },
    {
        "file": "lilith", "slug": "lilith", "nome": "Lilith", "articolo": "Lilith",
        "titolo": "Lilith nei segni e nelle case: significato karmico",
        "descrizione": "Lilith, la Luna Nera, nel tema natale: la forza istintiva. Significato in tutti i segni "
                       "e dalla prima alla dodicesima casa.",
        "intro": [
            "Lilith, detta anche Luna Nera, è il punto in cui l'orbita della Luna è più lontana dalla Terra. Qui "
            "si usa la Lilith media, che compie il giro dello zodiaco in circa nove anni e resta in ogni segno "
            "per circa nove mesi.",
            "Nella lettura karmica Lilith rappresenta l'istinto che non si lascia addomesticare: desideri, "
            "rifiuti e parti di sé che si tende a nascondere o a giudicare, e che chiedono di essere riconosciuti.",
        ],
    },
    {
        "file": "dodicesima", "slug": "dodicesima-casa", "nome": "Dodicesima casa", "articolo": "La dodicesima casa",
        "titolo": "Dodicesima casa nei segni: significato karmico",
        "descrizione": "La dodicesima casa nel tema natale: ciò che resta in ombra. Significato del segno sulla "
                       "cuspide, dall'Ariete ai Pesci.",
        "intro": [
            "La dodicesima casa è l'ultima delle dodici e precede l'Ascendente. Per la tradizione raccoglie ciò che "
            "è nascosto: l'inconscio, i bisogni di ritiro, le paure e le risorse che non si mostrano.",
            "Nella lettura karmica è il luogo di ciò che si porta da lontano. Il segno sulla sua cuspide colora "
            "questo mondo interiore; per calcolarlo serve l'ora di nascita.",
        ],
    },
    {
        "file": "retrogradi", "slug": "pianeti-retrogradi", "nome": "Pianeti retrogradi",
        "articolo": "I pianeti retrogradi",
        "titolo": "Pianeti retrogradi nel tema natale: significato karmico",
        "descrizione": "Mercurio, Venere, Marte e gli altri pianeti retrogradi nel tema natale: che cosa significano "
                       "nella lettura karmica.",
        "intro": [
            "Visto dalla Terra, un pianeta a volte sembra fermarsi e tornare indietro per qualche settimana o mese: "
            "è il moto retrogrado. È un effetto di prospettiva, perché anche la Terra si muove intorno al Sole. "
            "Il Sole e la Luna non sono mai retrogradi.",
            "Nella lettura karmica un pianeta retrogrado alla nascita lavora verso l'interno: i suoi temi si "
            "vivono in modo più riflessivo e spesso chiedono di essere ripresi e rivisti nel corso della vita.",
        ],
    },
    {
        "file": "aspetti_nodi", "slug": "pianeti-sui-nodi", "nome": "Pianeti sui Nodi", "articolo": "I pianeti sui Nodi",
        "titolo": "Pianeti sui Nodi lunari: significato nel tema natale",
        "descrizione": "Sole, Luna e pianeti congiunti al Nodo Nord o al Nodo Sud nel tema natale: che cosa "
                       "significano nella lettura karmica.",
        "intro": [
            "Quando un pianeta si trova vicino a uno dei Nodi lunari (qui entro 6 gradi) la sua energia si "
            "intreccia con l'asse karmico del tema. Sul Nodo Nord diventa parte della direzione di crescita, sul "
            "Nodo Sud è un talento già familiare, da usare senza restarne prigionieri.",
        ],
    },
]


def _e(testo: str) -> str:
    return escape(testo, quote=False)


def _a(testo: str) -> str:
    return escape(testo, quote=True)


def _voci(pagina: dict, dati: dict) -> list[tuple[str, str, list[tuple[str, str, str]]]]:
    """Le sezioni della pagina: (id, titolo h2, [(id, titolo h3, testo)])."""
    nome, art = pagina["nome"], pagina["articolo"]
    sezioni = []
    if "segni" in dati:
        if pagina["file"] == "dodicesima":
            voci = [(s, f"Dodicesima casa in {s.capitalize()}", dati["segni"][s]) for s in SIGNS]
            sezioni.append(("segni", "Il segno sulla cuspide", voci))
        else:
            voci = [(s, f"{nome} in {s.capitalize()}", dati["segni"][s]) for s in SIGNS]
            sezioni.append(("segni", f"{art} nei segni", voci))
    if "case" in dati:
        voci = [
            (f"casa-{i + 1}", f"{nome} in {ORDINALI[i]} casa", dati["case"][str(i + 1)]) for i in range(12)
        ]
        sezioni.append(("case", f"{art} nelle case", voci))
    if "pianeti" in dati:
        if pagina["file"] == "retrogradi":
            voci = [(k, f"{NAMES[k]} retrogrado", t) for k, t in dati["pianeti"].items()]
            sezioni.append(("pianeti", "Pianeta per pianeta", voci))
        else:
            voci = [(k, f"{NAMES[k]} sui Nodi", t) for k, t in dati["pianeti"].items()]
            sezioni.append(("pianeti", "Pianeta per pianeta", voci))
    return sezioni


def _testa(titolo: str, descrizione: str, percorso: str, og_titolo: str, json_ld: dict) -> str:
    url = SITO + percorso
    ld = json.dumps(json_ld, ensure_ascii=False, indent=1).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="it">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_e(titolo)}</title>
<meta name="description" content="{_a(descrizione)}">
<link rel="canonical" href="{url}">
<link rel="icon" href="/favicon.ico" sizes="32x32">
<link rel="icon" href="/icon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<meta name="theme-color" content="#ffd8b4" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#3b2a3a" media="(prefers-color-scheme: dark)">
<meta property="og:type" content="article">
<meta property="og:site_name" content="Tema karmico">
<meta property="og:locale" content="it_IT">
<meta property="og:title" content="{_a(og_titolo)}">
<meta property="og:description" content="{_a(descrizione)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITO}/anteprima.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="Tema karmico: «Da dove vieni, verso dove vai?» accanto a un pianeta color pesca">
<meta name="twitter:card" content="summary_large_image">
<link rel="stylesheet" href="/style.css">
<script type="application/ld+json">
{ld}
</script>
</head>
"""


def pagina_html(pagina: dict, dati: dict) -> str:
    percorso = f"/{pagina['slug']}/"
    sottotitolo = dati["titolo"].split("—", 1)[-1].strip()
    sottotitolo = sottotitolo[:1].upper() + sottotitolo[1:]
    sezioni = _voci(pagina, dati)
    json_ld = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": pagina["titolo"],
        "description": pagina["descrizione"],
        "inLanguage": "it",
        "url": SITO + percorso,
        "image": SITO + "/anteprima.png",
        "isPartOf": {"@type": "WebSite", "name": "Tema karmico", "url": SITO + "/"},
        "breadcrumb": {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Tema karmico", "item": SITO + "/"},
                {"@type": "ListItem", "position": 2, "name": pagina["nome"], "item": SITO + percorso},
            ],
        },
    }
    out = [_testa(pagina["titolo"], pagina["descrizione"], percorso,
                  f"{pagina['nome']} · {sottotitolo}", json_ld)]
    out.append(f"""<body>
<a class="salta" href="#contenuto">Vai al contenuto</a>
<header class="testata">
  <p class="marchio"><a href="/">Tema karmico</a></p>
  <h1>{_e(pagina["nome"])}</h1>
  <p class="sottotitolo">{_e(sottotitolo)}</p>
</header>

<main id="contenuto" class="approfondimento">
""")
    for i, par in enumerate(pagina["intro"]):
        cls = ' class="apertura"' if i == 0 else ""
        out.append(f"  <p{cls}>{_e(par)}</p>\n")
    out.append('  <p class="invito"><a class="bottone" href="/#t-modulo">Calcola il tuo tema karmico</a></p>\n')

    for sid, h2, voci in sezioni:
        out.append(f'\n  <nav class="indice" aria-labelledby="i-{sid}">\n')
        out.append(f'    <p id="i-{sid}" class="indice-titolo">{_e(h2)}</p>\n    <ol>\n')
        for vid, h3, _ in voci:
            etichetta = h3.removeprefix(pagina["nome"] + " ").removeprefix("in ")
            if sid == "case":
                etichetta = f"Casa {ROMANI[int(vid.split('-')[1]) - 1]}"
            elif sid == "pianeti":
                etichetta = NAMES[vid]
            out.append(f'      <li><a href="#{vid}">{_e(etichetta[:1].upper() + etichetta[1:])}</a></li>\n')
        out.append("    </ol>\n  </nav>\n")

    for sid, h2, voci in sezioni:
        out.append(f'\n  <section aria-labelledby="{sid}">\n    <h2 id="{sid}">{_e(h2)}</h2>\n')
        for vid, h3, testo in voci:
            out.append(f'    <h3 id="{vid}">{_e(h3)}</h3>\n    <p>{_e(testo)}</p>\n')
        out.append("  </section>\n")

    out.append("""
  <p class="nota"><strong>Una nota importante:</strong> la lettura è simbolica, non scientifica. Non descrive fatti e non prevede il futuro: prendila come un invito a osservarti con curiosità, non come una sentenza.</p>

  <section class="fine" aria-labelledby="t-tuo">
    <h2 id="t-tuo">E nel tuo tema?</h2>
    <p>Inserisci data, ora e luogo di nascita: il calcolo è gratuito, senza registrazione, e i dati non vengono salvati.</p>
    <p><a class="bottone" href="/#t-modulo">Calcola il tuo tema karmico</a></p>
  </section>

""")
    out.append(_altre(pagina["slug"]))
    out.append(f"""</main>

<footer class="piede">
  <p><a href="{SORGENTE}">Codice sorgente (AGPL-3.0)</a> · <a href="/privacy.html">Informativa sulla privacy</a></p>
  <p>Calcoli: Swiss Ephemeris (Astrodienst AG, AGPL)</p>
</footer>
</body>
</html>
""")
    return "".join(out)


def _altre(slug_corrente: str | None) -> str:
    """L'elenco degli approfondimenti (senza la pagina corrente)."""
    righe = ['  <nav class="altri" aria-labelledby="t-altri">\n',
             '    <h2 id="t-altri">Approfondimenti</h2>\n    <ul>\n']
    for p in PAGINE:
        if p["slug"] != slug_corrente:
            righe.append(f'      <li><a href="/{p["slug"]}/">{_e(p["nome"])}</a></li>\n')
    righe.append("    </ul>\n  </nav>\n")
    return "".join(righe)


def sitemap() -> str:
    righe = ['<?xml version="1.0" encoding="UTF-8"?>\n',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n',
             f"  <url><loc>{SITO}/</loc></url>\n"]
    for p in PAGINE:
        righe.append(f"  <url><loc>{SITO}/{p['slug']}/</loc></url>\n")
    righe.append("</urlset>\n")
    return "".join(righe)


def genera(testi_dir: Path) -> dict[str, str]:
    """Percorso relativo a frontend/ -> contenuto."""
    file = {}
    for p in PAGINE:
        dati = json.loads((Path(testi_dir) / f"{p['file']}.json").read_text(encoding="utf-8"))
        file[f"{p['slug']}/index.html"] = pagina_html(p, dati)
    file["sitemap.xml"] = sitemap()
    return file


def main() -> None:
    frontend = ROOT / "frontend"
    for rel, contenuto in genera(ROOT / "backend" / "testi").items():
        dest = frontend / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(contenuto, encoding="utf-8", newline="\n")
        print(dest.relative_to(ROOT))


if __name__ == "__main__":
    main()
