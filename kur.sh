#!/usr/bin/env bash
# Dodi installer (Linux/macOS):  ./kur.sh     options: --yes  --check  --uninstall  --lang en|tr
set -e
cd "$(dirname "$(readlink -f "$0" 2>/dev/null || echo "$0")")"
PY=python3
[ "$(uname)" = "Linux" ] && [ -x /usr/bin/python3 ] && PY=/usr/bin/python3
if ! command -v "$PY" >/dev/null 2>&1; then
    echo "Python 3 not found / Python 3 bulunamadı. Ubuntu/Debian: sudo apt install python3 python3-venv python3-tk"
    exit 1
fi
exec "$PY" kurulum/kur.py "$@"
