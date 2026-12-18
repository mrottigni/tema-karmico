#!/usr/bin/env bash
# Esegue un comando nel container di sviluppo con il progetto montato in /app.
# Uso:  bash dev/run.sh pytest -v      |  bash dev/run.sh python backend/scripts/fetch_ephe.py
# Opzione: PORT=8000 bash dev/run.sh ...  pubblica la porta sull'host.
ROOT="$(cd "$(dirname "$0")/.." && pwd -W 2>/dev/null || pwd)"
EXTRA=()
[ -n "$PORT" ] && EXTRA+=(-p "$PORT:$PORT")
MSYS_NO_PATHCONV=1 exec docker run --rm -i "${EXTRA[@]}" -e TK_DEV -v "$ROOT:/app" -w /app tema-karmico-dev "$@"
