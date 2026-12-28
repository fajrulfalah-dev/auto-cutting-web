#!/bin/sh
cd "$(dirname "$0")" || exit 1
set -e
[ -x venv/bin/python ] || python3 -m venv venv
[ -f venv/siap.txt ] || { venv/bin/python -m pip install -r requirements.txt && touch venv/siap.txt; }
[ -f pengaturan.env ] || cp pengaturan.contoh.env pengaturan.env
exec venv/bin/python app/server.py
