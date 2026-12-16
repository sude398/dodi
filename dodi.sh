#!/usr/bin/env bash
# Dodi - Linux/macOS başlatıcı. İlk çalıştırmada sanal ortamı kendisi kurar.
set -e
cd "$(dirname "$(readlink -f "$0")")"
if [ ! -x .venv/bin/python ]; then
    echo "İlk kurulum: sanal ortam oluşturuluyor..."
    python3 -m venv .venv
    .venv/bin/python -m pip install --upgrade pip
    .venv/bin/python -m pip install -r requirements.txt
fi
exec .venv/bin/python dodi_gui.py "$@"
