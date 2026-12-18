# Dati città

I file di dati non sono nel repository (vedi `.gitignore`). Provengono da
GeoNames (https://download.geonames.org/export/dump/, licenza CC BY 4.0).

Dalla radice del repository:

```bash
# 1. scarica cities1000, admin1CodesASCII, admin2Codes e i nomi italiani (da alternateNamesV2)
python backend/scripts/fetch_geonames.py

# 2. costruisce il database SQLite usato dall'API
python backend/scripts/build_cities.py \
    backend/data/geonames/cities1000.txt \
    backend/data/geonames/admin1CodesASCII.txt \
    backend/data/cities.sqlite \
    backend/data/geonames/alt_it.txt \
    backend/data/geonames/admin2Codes.txt
```

Gli ultimi due argomenti (nomi italiani, province) sono opzionali. Con Docker di sviluppo:
`bash dev/run.sh python backend/scripts/fetch_geonames.py`.

## Effemeridi Swiss Ephemeris

I file `.se1` (sepl_18, semo_18, seas_18) non sono nel repository. Provengono dal repository
ufficiale https://github.com/aloistr/swisseph (cartella `ephe`). Dalla radice del repository:

```bash
python backend/scripts/fetch_ephe.py     # scrive in backend/data/ephe/
```

Con Docker di sviluppo: `bash dev/run.sh python backend/scripts/fetch_ephe.py`.

Licenza: i file `.se1` sono distribuiti da Astrodienst con la stessa licenza della libreria Swiss Ephemeris
(AGPL oppure Swiss Ephemeris Professional Licence).
