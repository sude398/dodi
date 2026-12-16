#!/usr/bin/env bash
# Dodi - Linux/macOS başlatıcı. İlk çalıştırmada sanal ortamı kendisi kurar.
set -e
cd "$(dirname "$(readlink -f "$0")")"

# Linux'ta sistem Python'unu tercih et: onun Tk'si Xft kullanır (düzgün fontlar,
# Türkçe karakterler). Conda Python'unun Tk'si eski bitmap fontlara düşebiliyor.
PY=python3
if [ "$(uname)" = "Linux" ] && [ -x /usr/bin/python3 ]; then
    if ! /usr/bin/python3 -c "import tkinter, ensurepip" 2>/dev/null; then
        echo "Eksik paket: sudo apt install python3-tk python3-venv"
        exit 1
    fi
    PY=/usr/bin/python3
fi

if [ ! -x .venv/bin/python ]; then
    echo "İlk kurulum: sanal ortam oluşturuluyor..."
    "$PY" -m venv .venv
    .venv/bin/python -m pip install --upgrade pip
    .venv/bin/python -m pip install -r requirements.txt
fi
exec .venv/bin/python dodi_gui.py "$@"
