"""Objek bersama yang dipakai semua rute."""

import hashlib
from dataclasses import dataclass

from flask import Response, current_app, jsonify

from ..konfigurasi import Konfigurasi
from ..layanan import ringkasan_bulan
from ..penyimpanan import Bulan, Penyimpanan


@dataclass(frozen=True)
class Konteks:
    konfig: Konfigurasi
    simpanan: Penyimpanan
    password: str
    password_acak: bool

    @property
    def tanda_sesi(self) -> str:
        """Ganti password = semua sesi lama keluar."""
        return hashlib.sha256(self.password.encode()).hexdigest()[:16]


def konteks() -> Konteks:
    return current_app.extensions["auto_cutting"]


def simpanan() -> Penyimpanan:
    return konteks().simpanan


def tampil(B: Bulan) -> Response:
    """Jawaban API berisi keadaan terbaru satu bulan."""
    k = konteks()
    return jsonify(ringkasan_bulan(k.simpanan, B, k.konfig.simpan_hari))
