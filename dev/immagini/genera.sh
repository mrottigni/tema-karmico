#!/usr/bin/env bash
# Rigenera le immagini del sito (anteprima dei link e icone) da questi sorgenti, con Chrome senza finestra.
# Uso (Git Bash, dalla radice del repository): bash dev/immagini/genera.sh
set -euo pipefail
cd "$(dirname "$0")"
CHROME="${CHROME:-/c/Program Files/Google/Chrome/Application/chrome.exe}"
QUI="$(pwd -W 2>/dev/null || pwd)"
FE="../../frontend"
scatta() { # file html, larghezza, altezza, uscita
  "$CHROME" --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=1 \
    --default-background-color=00000000 --window-size="$2,$3" --screenshot="$QUI/$4" "file:///$QUI/$1" 2>/dev/null
}
scatta anteprima.html 1200 630 "$FE/anteprima.png"
scatta icona-apple.html 180 180 "$FE/apple-touch-icon.png"
cp icona.svg "$FE/icon.svg"
# favicon.ico per i browser che lo chiedono comunque: un'icona 32x32 con il PNG dentro (formato ICO moderno).
cat > icona-32.html <<'H'
<!DOCTYPE html><html><head><style>html,body{margin:0;width:32px;height:32px;overflow:hidden;background:transparent}img{width:32px;height:32px;display:block}</style></head><body><img src="icona.svg" alt=""></body></html>
H
scatta icona-32.html 32 32 icona-32.png
python - icona-32.png "$FE/favicon.ico" <<'P'
import struct, sys
png = open(sys.argv[1], "rb").read()
w, h = struct.unpack(">II", png[16:24])
ico = struct.pack("<HHH", 0, 1, 1) + struct.pack("<BBBBHHII", w % 256, h % 256, 0, 0, 1, 32, len(png), 22) + png
open(sys.argv[2], "wb").write(ico)
P
rm -f icona-32.html icona-32.png
echo "fatto: anteprima.png, apple-touch-icon.png, icon.svg, favicon.ico in frontend/"
