"""Aplikasi Flask: susun konfigurasi, keamanan, dan semua rute."""

import datetime as dt
import secrets

from flask import Flask

from ..konfigurasi import Konfigurasi
from ..penyimpanan import Penyimpanan
from . import akun, file, halaman, hasil, ie, kamus, keamanan, model
from .konteks import Konteks


def buat_aplikasi(konfig: Konfigurasi) -> Flask:
    """Buat aplikasi untuk satu folder data. Hanya boleh satu proses per folder data."""
    simpanan = Penyimpanan(konfig.data_dir)
    simpanan.rapikan_file()
    acak = not konfig.password
    password = konfig.password or simpanan.rahasia("password.txt", lambda: secrets.token_urlsafe(9))

    app = Flask(__name__, static_folder=None)
    app.config.update(
        SECRET_KEY=simpanan.rahasia("kunci_sesi.txt", lambda: secrets.token_hex(32)),
        MAX_CONTENT_LENGTH=konfig.max_upload_mb * 1024 * 1024,
        SESSION_COOKIE_NAME="auto_cutting",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=konfig.https,
        PERMANENT_SESSION_LIFETIME=dt.timedelta(hours=12),
    )
    app.json.sort_keys = False
    app.extensions["auto_cutting"] = Konteks(konfig, simpanan, password, password_acak=acak)

    keamanan.pasang(app)
    for bagian in (halaman, akun, file, model, kamus, ie, hasil):
        app.register_blueprint(bagian.rute)
    return app
