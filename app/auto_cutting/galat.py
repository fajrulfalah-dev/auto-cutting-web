"""Kesalahan yang pesannya ditampilkan ke pengguna."""


class Salah(Exception):
    """Permintaan tidak bisa diproses; pesannya ditampilkan apa adanya (HTTP 400)."""


class TidakDitemukan(Exception):
    """Bulan atau file yang diminta tidak ada (HTTP 404)."""
