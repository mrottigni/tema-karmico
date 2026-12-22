# Tema karmico

Sito pubblico che calcola un tema natale in chiave karmica: Nodi lunari, Saturno, Plutone, Chirone, Lilith media,
dodicesima casa. Backend FastAPI + pyswisseph (Swiss Ephemeris), frontend statico (HTML/CSS/JS senza dipendenze).

La lettura è simbolica e a scopo di riflessione: non ha alcun fondamento scientifico e non sostituisce
consulti medici, psicologici o legali. I dati di nascita non vengono salvati né registrati nei log.

## Avvio locale (Docker)

`pyswisseph` non ha wheel per Windows, quindi lo sviluppo avviene in un container Linux. Dalla radice del repository
(in Git Bash su Windows):

```bash
docker build -t tema-karmico-dev dev/          # una volta sola
bash dev/run.sh python backend/scripts/fetch_ephe.py      # effemeridi
bash dev/run.sh python backend/scripts/fetch_geonames.py  # dati GeoNames
# poi build_cities.py (vedi sotto)
TK_DEV=1 PORT=8000 bash dev/run.sh uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8000
```

Con `TK_DEV=1` l'app serve anche `frontend/`: apri http://localhost:8000. Test:

```bash
bash dev/run.sh pytest backend/tests -v
```

## Ricostruire i dati (non sono nel repository)

Dettagli in `backend/data/README.md`.

```bash
python backend/scripts/fetch_geonames.py
python backend/scripts/build_cities.py \
    backend/data/geonames/cities1000.txt backend/data/geonames/admin1CodesASCII.txt \
    backend/data/cities.sqlite backend/data/geonames/alt_it.txt backend/data/geonames/admin2Codes.txt
python backend/scripts/fetch_ephe.py      # sepl_18, semo_18, seas_18 in backend/data/ephe/
```

## Testi

Le interpretazioni stanno in `backend/testi/*.json`. Dopo ogni modifica:

```bash
bash dev/run.sh pytest backend/tests/test_testi.py
```

Gli stessi testi formano le pagine di approfondimento (`frontend/nodo-nord/`, `frontend/saturno/`, ...) e
`frontend/sitemap.xml`, file statici pensati per i motori di ricerca. Dopo ogni modifica ai testi rigenerali
(`test_pagine.py` fallisce se non corrispondono più):

```bash
python backend/scripts/build_pagine.py
```

`backend/tests/test_reference.py` confronta l'app con calcoli indipendenti da Meeus, *Astronomical Algorithms*
(Sole, Luna, Nodo vero, Lilith media, Ascendente, MC; tolleranze 0,1° e 0,2° per l'Ascendente). Viene saltato se
mancano database città ed effemeridi.

## Deploy sulla VPS (Docker dietro Traefik)

Il sito gira in un contenitore Docker dietro il Traefik già presente sulla VPS (condiviso con altri
servizi), con una rete Docker sua. Traefik fa https (Let's Encrypt), HSTS, un limite largo di richieste
(180 richieste al minuto per IP, contando anche pagine e caratteri) e rifiuta corpi oltre 8 KB; l'app aggiunge le altre intestazioni di sicurezza e il suo
limite (per IP, sull'IP che Traefik scrive in `X-Real-IP` scartando quello del client: 120 ricerche di città
e 30 calcoli al minuto, contati a parte).
Il contenitore non pubblica porte, scrive su disco solo i totali delle visite (vedi "Statistiche"), non tiene registri degli accessi e non ha bisogno di
internet: l'immagine contiene già città ed effemeridi, quindi si costruisce qui e si porta sulla VPS.

**Su questo computer** (Git Bash, dalla radice del repository; `V` è la data di oggi):

```bash
V=20261218
bash dev/run.sh pytest backend/tests -q                       # tutto verde
docker build -f deploy/Dockerfile -t tema-karmico:$V .
mkdir -p dist && docker save tema-karmico:$V | gzip > dist/tema-karmico-$V.tar.gz
python -c "import hashlib,sys; p=sys.argv[1]; print(hashlib.sha256(open(p,'rb').read()).hexdigest()+'  '+p.split('/')[-1])" dist/tema-karmico-$V.tar.gz
scp dist/tema-karmico-$V.tar.gz deploy/docker-compose.yml deploy/.env.esempio root@srv2158587.hstgr.cloud:/root/tema-karmico/
```

(Prima volta: sulla VPS `mkdir -p /root/tema-karmico`. L'impronta si calcola con Python perché `sha256sum` di
Git Bash scrive ` *nome` e non coinciderebbe con quella calcolata su Linux.)

**Sulla VPS** (terminale, come root):

1. Controlla Traefik e l'indirizzo. Traefik deve girare in rete `host` (altrimenti non raggiunge la rete
   `tema-karmico`), **non** deve avere il registro degli accessi attivo e il livello del suo log non deve essere
   `DEBUG` (in entrambi i casi scriverebbe gli IP completi, contro l'informativa privacy):
   ```bash
   T=$(docker ps --format '{{.Names}} {{.Image}}' | awk 'tolower($2) ~ /traefik/ {print $1; exit}'); [ -n "$T" ] && echo "$T" || echo "Traefik non trovato: fermati"
   docker inspect -f '{{.HostConfig.NetworkMode}}' "$T"                     # atteso: host
   docker inspect -f '{{json .Args}} {{json .Config.Cmd}} {{json .Config.Env}}' "$T" | grep -ioE 'accesslog[^,"]*|log[._]level[^,"]*' || echo "niente accesslog ne' livello di log impostati"
   docker inspect -f '{{range .Mounts}}{{.Source}} {{end}}' "$T"            # file di configurazione montati
   getent hosts temakarmico.com                                             # atteso: l'IP della VPS
   ```
   Se tra i file montati c'è una configurazione di Traefik (`traefik.yml`, `traefik.toml`), cerca lì `accessLog` e
   `level`. Se la rete non è `host`, se il registro degli accessi è attivo o il livello è `DEBUG`, fermati: va deciso
   prima di andare avanti. Annota anche i nomi del punto d'ingresso https e del risolutore dei certificati (servono
   al passo 3) e se Traefik rimanda già da http a https per tutti i siti (`redirections` o `redirectscheme`).
2. Controlla l'impronta (deve coincidere con quella stampata qui) e carica l'immagine:
   ```bash
   cd /root/tema-karmico && sha256sum tema-karmico-20261218.tar.gz
   gunzip -c tema-karmico-20261218.tar.gz | docker load
   ```
3. Prima installazione:
   ```bash
   mkdir -p /docker/tema-karmico && cp docker-compose.yml /docker/tema-karmico/
   cp .env.esempio /docker/tema-karmico/.env && nano /docker/tema-karmico/.env
   ```
   In `.env`: `TEMA_VERSIONE=20261218`, `TEMA_HOST=temakarmico.com`, `TEMA_HOST_WWW=www.temakarmico.com`,
   `TEMA_HOST_VECCHIO=karmico.srv2158587.hstgr.cloud` (i due nomi che rimandano a quello principale), e i valori di
   `TRAEFIK_INGRESSO_HTTPS` e `TRAEFIK_RISOLUTORE` presi dagli argomenti di Traefik annotati al passo 1
   (`--entrypoints.<nome>.address=:443` e `--certificatesresolvers.<nome>...`; sulla VPS attuale: `websecure` e
   `letsencrypt`).
4. Avvio e verifica:
   ```bash
   cd /docker/tema-karmico && docker compose up -d && sleep 70 && docker compose ps   # atteso: (healthy)
   curl -sI https://temakarmico.com/ | grep -iE '^HTTP|strict-transport|content-security'
   curl -sI http://temakarmico.com/ | head -1       # atteso: un rimando (301/302/308) verso https
   ```
   Il primo certificato può richiedere un minuto. Poi apri il sito nel browser e fai un calcolo. Se l'indirizzo
   `http://` risponde 404 invece di rimandare a https, Traefik non ha il rimando generale: va aggiunto (decisione da
   prendere, perché toccherebbe la configurazione comune).

**Dalla versione 20261222** serve anche il nuovo `docker-compose.yml` (volume delle statistiche): copialo in
`/docker/tema-karmico/` prima di `docker compose up -d`.

**Aggiornamenti:** su questo computer gli stessi comandi con una nuova `V`; sulla VPS solo il passo 2 (con il
nuovo nome del file), poi in `/docker/tema-karmico/.env` cambia `TEMA_VERSIONE` e
`docker compose up -d`. Per tornare indietro basta rimettere la versione precedente (resta caricata finché non la
togli con `docker image rm tema-karmico:<versione>`). I vecchi `.tar.gz` in `/root/tema-karmico` si possono
cancellare dopo aver verificato la nuova versione. Il comando `docker compose` va dato solo nella cartella
`/docker/tema-karmico`: non tocca gli altri progetti della VPS.

Anteprima dei link e icone: `frontend/anteprima.png` (1200×630, quella che mostrano WhatsApp, Telegram e i social),
`favicon.ico`, `icon.svg` e `apple-touch-icon.png` si rigenerano dai sorgenti in `dev/immagini/` con
`bash dev/immagini/genera.sh` (serve Chrome). I tag `og:url` e `og:image` in `frontend/index.html` contengono il
dominio del sito: se cambia, vanno aggiornati.

La CSP (in `backend/app/main.py`) vieta script e stili inline: il frontend è scritto di conseguenza, non aggiungere
`<style>`, `style="..."` o gestori `onclick=`.

## Statistiche

Con `TK_STATS_DB` impostata (lo fa `deploy/docker-compose.yml`) l'app conta le aperture di ogni pagina, i temi
calcolati e i siti di provenienza. Salva solo totali giornalieri, ogni minuto, nel volume
`tema-karmico-statistiche`: niente IP, orari, browser o dati di nascita. Quindi conta le aperture, non le persone;
anche aprire un link condiviso conta come tema calcolato. I robot che si dichiarano sono esclusi.
Se cambi ciò che si salva, aggiorna `frontend/privacy.html`.

Per leggere gli ultimi 30 giorni, sulla VPS:

```bash
cd /docker/tema-karmico && docker compose exec tema-karmico python backend/app/statistiche.py 30
```

## Licenza e codice sorgente (AGPL-3.0)

Il progetto è sotto AGPL-3.0 (vedi `LICENSE`): chi usa il sito via rete deve poter ottenere il codice sorgente,
comprese le tue modifiche. Imposta `SOURCE_URL` all'inizio di `frontend/app.js` con l'URL del repository pubblico:
il link "codice sorgente" del sito punta lì. Swiss Ephemeris è usata con licenza AGPL (i file `.se1` delle
effemeridi seguono la stessa licenza della libreria: AGPL / Swiss Ephemeris Licence di Astrodienst); i dati delle città sono di
GeoNames (CC BY 4.0) e l'attribuzione deve restare visibile nel sito.
I caratteri Instrument Serif e Instrument Sans (in `frontend/fonts/`, con le loro licenze) sono sotto SIL Open
Font License 1.1 e vengono serviti dal sito stesso, senza risorse esterne.

## Prima di pubblicare

- [x] `SOURCE_URL` in `frontend/app.js` impostato all'URL reale del repository
- [x] Contatto del titolare del trattamento compilato in `frontend/privacy.html`
- [x] Traefik sulla VPS in rete `host` e senza registro degli accessi (passo 1)
- [x] Repository sorgente pubblicato (AGPL-3.0)
- [x] Attribuzione GeoNames (CC BY) presente nel sito
- [x] `pytest backend/tests -v` tutto verde; certificato HTTPS attivo
