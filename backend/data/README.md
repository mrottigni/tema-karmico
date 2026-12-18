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
