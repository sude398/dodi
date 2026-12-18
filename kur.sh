#!/usr/bin/env bash
# Dodi kurulumu (Linux/macOS):  ./kur.sh     seçenekler: --evet  --kontrol  --kaldir
set -e
cd "$(dirname "$(readlink -f "$0" 2>/dev/null || echo "$0")")"
PY=python3
[ "$(uname)" = "Linux" ] && [ -x /usr/bin/python3 ] && PY=/usr/bin/python3
if ! command -v "$PY" >/dev/null 2>&1; then
    echo "Python 3 bulunamadı. Ubuntu/Debian: sudo apt install python3 python3-venv python3-tk"
    exit 1
fi
exec "$PY" kurulum/kur.py "$@"
