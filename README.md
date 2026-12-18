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

`backend/tests/test_reference.py` confronta l'app con calcoli indipendenti da Meeus, *Astronomical Algorithms*
(Sole, Luna, Nodo vero, Lilith media, Ascendente, MC; tolleranze 0,1° e 0,2° per l'Ascendente). Viene saltato se
mancano database città ed effemeridi.

## Deploy su VPS (Linux, Debian/Ubuntu)

Sostituisci `tema.example.org` con il tuo dominio.

1. Utente e codice:
   ```bash
   sudo useradd --system --home /srv/tema-karmico --shell /usr/sbin/nologin temakarmico
   sudo git clone <URL-del-repository> /srv/tema-karmico
   ```
2. Ambiente Python 3.12+ (come root, prima del passo 3). Servono `python3-venv` e, se `pyswisseph` non ha una
   wheel per la piattaforma, `build-essential python3-dev`:
   ```bash
   sudo apt install python3-venv build-essential python3-dev
   cd /srv/tema-karmico && sudo python3 -m venv .venv && sudo .venv/bin/pip install -r requirements.txt
   ```
3. Dati: esegui i tre comandi della sezione "Ricostruire i dati" con `.venv/bin/python` (come root, dopo il
   passo 2), poi `sudo chown -R temakarmico: backend/data`. Il servizio legge soltanto, non scrive nulla.
4. Servizio: `sudo cp deploy/tema-karmico.service /etc/systemd/system/ && sudo systemctl enable --now tema-karmico`.
   Gira con **un solo worker** (il limite di richieste è in memoria) e ascolta solo su 127.0.0.1:8000.
5. Nginx: `sudo apt install nginx certbot`, copia `deploy/nginx.conf` in `/etc/nginx/conf.d/tema-karmico.conf`,
   imposta `server_name` e i percorsi. Prima del certificato commenta il blocco `server` su 443, poi:
   ```bash
   sudo install -d -m 0750 -o www-data -g adm /var/log/tema-karmico   # serve prima di nginx -t (vedi passo 6)
   sudo mkdir -p /var/www/certbot && sudo nginx -t && sudo systemctl reload nginx
   sudo certbot certonly --webroot -w /var/www/certbot -d tema.example.org
   ```
   Riattiva il blocco 443 e ricarica Nginx. Verifica con `nginx -t`.
6. Log del sito: Nginx li scrive in `/var/log/tema-karmico/` (non in `/var/log/nginx/`, dove la regola di rotazione
   del pacchetto da 14 giorni li rivendicherebbe). La cartella è già stata creata al passo 5; installa la rotazione:
   ```bash
   sudo install -m 0644 deploy/logrotate.conf /etc/logrotate.d/tema-karmico   # giornaliero, 7 copie
   sudo logrotate -d /etc/logrotate.conf   # prova a secco: nessun "error"
   ```
7. Log globali di Nginx: le richieste che non arrivano a questo sito (scansioni, accessi per IP) finirebbero nei log
   predefiniti con IP completo. Aggiungi un server predefinito che le scarta:
   ```nginx
   server {
       listen 80 default_server;
       listen [::]:80 default_server;
       listen 443 ssl default_server;
       listen [::]:443 ssl default_server;
       ssl_reject_handshake on;
       access_log off;
       return 444;
   }
   ```
   e in `/etc/nginx/nginx.conf` imposta `access_log off;` e `error_log /var/log/nginx/error.log crit;`
   Quei log globali ruotano con `/etc/logrotate.d/nginx`, che di serie conserva 14 copie: **imposta `rotate 7`** (un
   aggiornamento del pacchetto può ripristinare il valore, ricontrollalo).
8. Journald: l'output di uvicorn (avvio ed eventuali traceback, mai dati di nascita) finisce nel journal di systemd,
   la cui conservazione predefinita è molto più lunga. In `/etc/systemd/journald.conf` imposta
   `MaxRetentionSec=7day`, poi `sudo systemctl restart systemd-journald`.

La CSP in `nginx.conf` vieta script e stili inline: il frontend è scritto di conseguenza, non aggiungere `<style>`,
`style="..."` o gestori `onclick=`.

## Licenza e codice sorgente (AGPL-3.0)

Il progetto è sotto AGPL-3.0 (vedi `LICENSE`): chi usa il sito via rete deve poter ottenere il codice sorgente,
comprese le tue modifiche. Imposta `SOURCE_URL` all'inizio di `frontend/app.js` con l'URL del repository pubblico:
il link "codice sorgente" del sito punta lì. Swiss Ephemeris è usata con licenza AGPL (i file `.se1` delle
effemeridi seguono la stessa licenza della libreria: AGPL / Swiss Ephemeris Licence di Astrodienst); i dati delle città sono di
GeoNames (CC BY 4.0) e l'attribuzione deve restare visibile nel sito.

## Prima di pubblicare

- [ ] `SOURCE_URL` in `frontend/app.js` impostato all'URL reale del repository
- [ ] Contatto del titolare del trattamento compilato in `frontend/privacy.html`
- [ ] `server_name` (e percorsi) in `deploy/nginx.conf` sostituiti
- [ ] Repository sorgente pubblicato (AGPL-3.0)
- [ ] Attribuzione GeoNames (CC BY) presente nel sito
- [ ] `pytest backend/tests -v` tutto verde; certificato HTTPS attivo
