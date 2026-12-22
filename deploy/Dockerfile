# Contenitore di produzione di Tema karmico (si costruisce dalla radice del repository):
#   docker build -f deploy/Dockerfile -t tema-karmico:AAAAMMGG .
# Servono i dati in backend/data (cities.sqlite ed ephe/): vedi README, "Ricostruire i dati".
# Il contenitore scrive solo i totali delle visite in /dati (un volume) e non ha bisogno di internet.

FROM python:3.12-slim AS compila
RUN apt-get update && apt-get install -y --no-install-recommends build-essential \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt /tmp/requirements.txt
RUN pip wheel --no-cache-dir --wheel-dir /wheels -r /tmp/requirements.txt

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 TK_FRONTEND=1
COPY --from=compila /wheels /wheels
RUN pip install --no-cache-dir --no-index /wheels/* && rm -rf /wheels \
    && useradd --system --uid 10002 --no-create-home temakarmico \
    && mkdir /dati && chown temakarmico /dati

WORKDIR /app
COPY LICENSE /app/LICENSE
COPY frontend /app/frontend
COPY backend/app /app/backend/app
COPY backend/testi /app/backend/testi
COPY backend/data/cities.sqlite /app/backend/data/cities.sqlite
COPY backend/data/ephe/*.se1 /app/backend/data/ephe/

USER temakarmico
EXPOSE 8000

HEALTHCHECK --interval=60s --timeout=5s --retries=3 CMD \
    python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=3)"

# Nessun registro degli accessi; un solo processo (il limite di richieste e' in memoria).
CMD ["uvicorn", "app.main:app", "--app-dir", "backend", "--host", "0.0.0.0", "--port", "8000", \
     "--workers", "1", "--no-access-log", "--no-server-header"]
