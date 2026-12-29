"""Penjagaan akses, header keamanan, dan jawaban kesalahan."""

from flask import Flask, abort, jsonify, request, session

from ..galat import Salah, TidakDitemukan
from .konteks import konteks


def pasang(app: Flask) -> None:
    """Daftarkan penjagaan dan penanganan kesalahan ke aplikasi."""
    app.before_request(_jaga)
    app.after_request(_kepala)
    app.register_error_handler(Salah, _salah)
    for kesalahan in (404, TidakDitemukan):
        app.register_error_handler(kesalahan, _tidak_ditemukan)
    app.register_error_handler(413, _terlalu_besar)
    app.register_error_handler(500, _kesalahan_server)


def _jaga():
    if not request.path.startswith("/api/"):
        return None
    if request.method != "GET" and request.headers.get("X-Aplikasi") != "auto-cutting":
        abort(403)
    if request.path != "/api/masuk" and session.get("s") != konteks().tanda_sesi:
        return jsonify(pesan="Silakan masuk dulu."), 401
    return None


def _kepala(r):
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["Referrer-Policy"] = "same-origin"
    r.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:"
    )
    if request.path.startswith("/api/"):
        r.headers["Cache-Control"] = "no-store"
    return r


def _salah(e):
    return jsonify(pesan=str(e)), 400


def _tidak_ditemukan(e):
    return jsonify(pesan="Data tidak ditemukan. Muat ulang halaman."), 404


def _terlalu_besar(e):
    return (
        jsonify(pesan=f"File terlalu besar. Batasnya {konteks().konfig.max_upload_mb} MB sekali kirim."),
        413,
    )


def _kesalahan_server(e):
    jenis = type(getattr(e, "original_exception", None) or e).__name__
    return jsonify(pesan=f"Terjadi kesalahan di server ({jenis}). Detailnya ada di log server."), 500
