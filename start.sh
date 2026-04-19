#!/usr/bin/env bash
# One-click starter voor de Herinneringen demo-app (macOS/Linux).
set -e

cd "$(dirname "$0")"

echo "=== Herinneringen demo-app ==="
echo

if ! command -v python3 >/dev/null 2>&1; then
    echo "[FOUT] python3 niet gevonden. Installeer Python 3.10+."
    exit 1
fi

if [ ! -x ".venv/bin/python" ]; then
    echo "[1/3] Virtuele omgeving aanmaken (.venv)..."
    python3 -m venv .venv
else
    echo "[1/3] Virtuele omgeving bestaat al (.venv)."
fi

echo "[2/3] Dependencies installeren..."
.venv/bin/python -m pip install --quiet --upgrade pip
.venv/bin/python -m pip install --quiet -r requirements.txt

echo "[3/3] Server starten op http://127.0.0.1:5000"
echo "Druk Ctrl+C om te stoppen."
echo

# Open browser in achtergrond
(sleep 2 && (xdg-open http://127.0.0.1:5000 2>/dev/null || open http://127.0.0.1:5000 2>/dev/null)) &

exec .venv/bin/python app.py
