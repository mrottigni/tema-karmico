# Tema astrale karmico — documento di progetto

Data: 2026-12-18

## Intento e perché

Un sito pubblico, in italiano, gratuito e senza registrazione: chiunque inserisce data, ora e luogo di nascita e riceve una **lettura karmica completa** del proprio tema natale. Nessuna parte a pagamento, nessuna raccolta contatti: l'obiettivo è offrire una lettura curata, comprensibile a chi non conosce l'astrologia, e facile da condividere.

## Obiettivi

- Calcolo preciso (qualità "da riferimento") dei punti karmici a partire da data, ora, luogo.
- Risultato leggibile da un profano: testi in italiano semplice, non solo gradi e simboli.
- Gestione corretta di luogo → coordinate → fuso orario storico, inclusa l'ora legale italiana irregolare (anni '40–'70).
- Pubblicazione su VPS Hostinger dell'utente.

## Non-obiettivi

- Account utente, salvataggio dei temi, storico.
- Monetizzazione, newsletter, form di contatto, consulenze.
- Sinastria (tema di coppia), transiti, progressioni, rivoluzioni solari.
- Lingue diverse dall'italiano (per ora).

## Anti-obiettivi (fallimento anche se "funziona")

- Calcoli sbagliati per errori di fuso/ora legale (il caso più comune nei siti amatoriali).
- Testi copiati o parafrasati da siti/libri esistenti (copyright).
- Conservare o registrare nei log i dati di nascita degli utenti.
- Presentare l'astrologia come scienza: in pagina deve esserci una breve nota che la lettura è simbolica/di riflessione.

## Vincoli

- **Licenza Swiss Ephemeris (AGPL)**: essendo un servizio pubblico, il codice sorgente completo del sito va reso disponibile (link in pagina a un repository pubblico). **Confermato dall'utente**: il codice sarà pubblicato; il progetto è quindi rilasciato sotto AGPL-3.0. Repository e account da definire al momento della messa online.
- **Dati GeoNames** (CC-BY 4.0): richiedono attribuzione in pagina.
- Deploy su VPS Hostinger (Linux), dietro HTTPS.

## Approcci considerati

| | Approccio | Pro | Contro |
|---|---|---|---|
| A | Pagina statica, calcolo approssimato in JS | Nessun server | Chiron solo approssimato; città e fusi storici da includere nel browser, pagina pesante |
| **B** | **Backend Python con Swiss Ephemeris + frontend statico** | Precisione di riferimento su tutti i punti; fusi storici corretti con il database IANA; ricerca città locale | Un servizio da mantenere; obbligo AGPL di pubblicare il sorgente |
| C | Swiss Ephemeris compilata per il browser (WASM) | Precisa, nessun server | Pagina di alcuni MB; restano città e fusi da includere nel browser; stessa AGPL |

**Scelto: B** (scelta dell'utente). Motivo: massima precisione, il problema più insidioso (luogo e ora legale storica) si risolve bene lato server, la VPS è già disponibile.

## Decisioni prese dall'utente

- Sito pubblico per chiunque.
- Lettura completa gratuita.
- Approccio B, server Python, deploy su VPS Hostinger.

## Decisioni mie (correggibili)

### Calcolo
- Libreria: **pyswisseph** usata direttamente (non wrapper di terze parti), con i file di effemeridi `.se1` necessari per Chiron (range 1800–2399 sufficiente).
- Intervallo di date ammesso: **1900–2100**.
- Punti calcolati e mostrati:
  - **Nodo Nord e Nodo Sud** — nodo **vero** (True Node); Sud = Nord + 180°.
  - **Saturno**, **Plutone**, **Chirone**.
  - **Lilith** — Luna Nera **media** (Mean Apogee).
  - **XII casa**: segno sulla cuspide e pianeti al suo interno.
  - **Pianeti retrogradi** (tutti i pianeti da Mercurio a Plutone): elenco con breve testo.
  - Contesto essenziale: Sole, Luna, Ascendente (segno), mostrati in sintesi senza lettura lunga.
- Per ogni punto karmico: segno, grado, casa, retrogradazione.
- Aspetti: solo **congiunzioni e opposizioni** strette (orbe 6°) dei Nodi con i pianeti, con un testo breve generico per pianeta. Altri aspetti fuori scope.
- Sistema di case: **Placidus**; sopra i 66° di latitudine, dove Placidus non è definito, si passa a **Porfirio** con una nota.
- **Ora di nascita sconosciuta**: casella "non conosco l'ora" → calcolo a mezzogiorno locale, niente case/Ascendente/XII casa, avviso che il Nodo e la Luna possono essere leggermente imprecisi.

### Luogo e fuso
- Ricerca città con autocompletamento su dataset **GeoNames cities1000** caricato in memoria/SQLite lato server (nome, nome alternativo italiano dove presente, provincia/regione, nazione, lat/lon, fuso IANA).
- Il fuso è quello IANA della città (dal dataset GeoNames); conversione ora locale → UTC con `zoneinfo` (database IANA, che include le irregolarità storiche italiane).
- Ora ambigua (cambio d'ora, ore ripetute) o inesistente: si usa la prima occorrenza e si mostra un avviso.
- Il risultato mostra sempre il fuso usato (es. "UTC+2, ora legale"). Un campo **avanzato facoltativo** (chiuso di default) permette di forzare manualmente lo scostamento da UTC, per i casi in cui il database IANA non è affidabile (Italia 1943–45 divisa tra Nord e Sud, molti Paesi esteri prima del 1970). In quella fase si mostra un avviso accanto all'ora per le nascite italiane 1940–1946. Riferimento: IANA; nessun confronto automatico con altri atlanti. *(Scelta mia, dalla revisione.)*

### Interpretazioni
- Testi originali in italiano scritti da me, salvati come file di dati (JSON o YAML) separati dal codice, così l'utente può rivederli/modificarli senza toccare il codice.
- Insieme dei testi:
  - Nodo Nord per segno (12) e per casa (12); il Nodo Sud è letto come "polo opposto" con testi propri per segno (12) e casa (12).
  - Saturno, Plutone, Chirone, Lilith: per segno (12) e per casa (12) ciascuno.
  - Cuspide della XII casa per segno (12).
  - Retrogradazione per pianeta (8).
  - Congiunzione/opposizione ai Nodi per pianeta (≈10).
  - Totale ≈ 180 testi, 80–150 parole ciascuno.
  - **Deciso dall'utente**: nessuna revisione obbligatoria prima del lancio. Si pubblica la prima versione; l'utente la rivede dopo, modificando i file dei testi. I testi fanno quindi parte dello sviluppo, non di una fase di approvazione separata.
- Una sezione introduttiva fissa che spiega cos'è il tema karmico e la nota "lettura simbolica, non scientifica".

### Interfaccia
- Pagina unica: modulo in alto (nome facoltativo, data, ora o "non conosco l'ora", città con autocompletamento) → risultato sotto, senza ricaricare la pagina.
- Risultato: ruota zodiacale in **SVG** con case e solo i punti mostrati, poi una sezione per punto con titolo, posizione e testo.
- Pulsanti "Copia link" (i dati sono nei parametri dell'URL dopo il `#`, così non arrivano al server nei log) e "Stampa / salva PDF" (stile di stampa dedicato).
- Responsive, utilizzabile da telefono.
- Frontend in HTML/CSS/JS semplice, senza framework.

### Backend e privacy
- **FastAPI** + **uvicorn**. Endpoint: `GET /api/citta?q=` (autocompletamento), `POST /api/tema` (calcolo, restituisce JSON con posizioni e chiavi dei testi o testi già risolti).
- Nessun salvataggio dei dati di nascita; i log di accesso non registrano i corpi delle richieste.
- Limite di richieste per IP (es. 30/min) per evitare abusi.
- Nessuno strumento di statistiche e nessun cookie, quindi nessun banner. Pagina "Privacy" breve (GDPR): cosa viene elaborato, che nulla è salvato, log di Nginx con IP anonimizzato (ultimo ottetto azzerato) tenuti 7 giorni. *(Scelta mia, dalla revisione.)*

### Deploy
- Su VPS: Nginx come reverse proxy e server dei file statici, servizio systemd per uvicorn, certificato Let's Encrypt.
- Repository pubblico del codice (vincolo AGPL) con link nel piè di pagina.

### Test
- Test automatici del calcolo confrontati con valori di riferimento noti (es. carte di nascita pubbliche calcolate con Astrodienst), inclusi almeno: un nato in Italia in ora legale anni '60, uno con ora sconosciuta, uno oltre 66° di latitudine.

## Lasciato al builder

- Struttura delle cartelle, nomi dei file, formato esatto del JSON.
- Stile grafico (palette, font, icone dei segni) entro "sobrio, leggibile, mistico ma non kitsch".
- Come caricare e indicizzare il dataset delle città.
- Dettagli di configurazione di Nginx/systemd.
