# Ambiente di sviluppo e test (Linux, come la VPS). pyswisseph non ha wheel per Windows.
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends build-essential && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir pyswisseph fastapi uvicorn tzdata pytest httpx
WORKDIR /app
