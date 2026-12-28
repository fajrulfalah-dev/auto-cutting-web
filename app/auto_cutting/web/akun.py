"""Masuk dan keluar dengan satu password bersama."""

import hmac
import time
from collections import defaultdict

from flask import Blueprint, jsonify, request, session

from ..galat import Salah
from .konteks import konteks

rute = Blueprint("akun", __name__, url_prefix="/api")

BATAS_GAGAL = 10
JEDA_GAGAL = 300  # detik
_gagal: dict[str, list[float]] = defaultdict(list)


@rute.post("/masuk")
def masuk():
    k, ip, kini = konteks(), request.remote_addr, time.time()
    _gagal[ip] = [t for t in _gagal[ip] if kini - t < JEDA_GAGAL]
    if len(_gagal[ip]) >= BATAS_GAGAL:
        raise Salah("Terlalu banyak percobaan. Tunggu 5 menit, lalu coba lagi.")
    dikirim = str((request.get_json(silent=True) or {}).get("password", ""))
    if not hmac.compare_digest(dikirim.encode(), k.password.encode()):
        _gagal[ip].append(kini)
        raise Salah("Password salah.")
    _gagal.pop(ip, None)
    session.permanent = True
    session["s"] = k.tanda_sesi
    return jsonify(ok=True)


@rute.post("/keluar")
def keluar():
    session.clear()
    return jsonify(ok=True)
