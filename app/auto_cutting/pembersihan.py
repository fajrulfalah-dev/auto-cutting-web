"""Pembersihan memori dan penghapusan otomatis Excel daily asli."""

import ctypes
import datetime as dt
import gc
import logging
import os
import time

from .aturan import GEDUNG
from .penyimpanan import Penyimpanan

log = logging.getLogger(__name__)
JEDA_PERIKSA = 12 * 3600  # detik


def bersihkan_memori() -> None:
    """Kembalikan memori ke sistem setelah memproses file besar."""
    gc.collect()
    try:
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except OSError:
        pass  # selain Linux tidak perlu


def bersihkan_daily(simpanan: Penyimpanan, simpan_hari: int, kini: dt.datetime | None = None) -> int:
    """Hapus Excel daily asli. Hasil: jumlah file terhapus.

    Syaratnya: bulan sudah lewat simpan_hari hari, report sudah dibuat, file sudah
    tersimpan selama itu juga, dan hasil bacanya ada. Hasil baca tidak ikut dihapus.
    """
    if not simpan_hari:
        return 0
    kini = kini or dt.datetime.now()
    jeda = dt.timedelta(days=simpan_hari)
    n = 0
    for b in simpanan.semua_bulan():
        akhir = (dt.datetime(int(b[:4]), int(b[5:]), 1) + dt.timedelta(days=32)).replace(day=1)
        if kini < akhir + jeda:
            continue
        with simpanan.kunci:
            B = simpanan.bulan(b)
            ubah = False
            if not B.s.get("hasil"):
                continue
            for x in B.s["file"]:
                if x.get("jenis") not in GEDUNG or x.get("asli_dihapus"):
                    continue
                if kini < dt.datetime.fromisoformat(x["waktu"]) + jeda:
                    continue
                try:
                    if not (B.isi(x) or {}).get("baris"):
                        continue
                    path = B.path_asli(x)
                    if os.path.exists(path):
                        os.remove(path)
                        n += 1
                    x["asli_dihapus"] = True
                    ubah = True
                except (OSError, ValueError):
                    log.exception("Daily asli bulan %s gagal dihapus.", b)
            if ubah:
                B.simpan()
    if n:
        log.info("%d file daily asli dihapus otomatis (ringkasannya tetap ada).", n)
    return n


def jaga_kebersihan(simpanan: Penyimpanan, simpan_hari: int) -> None:
    """Periksa daily lama terus-menerus. Dijalankan di thread terpisah."""
    while True:
        try:
            bersihkan_daily(simpanan, simpan_hari)
        except Exception:
            log.exception("Pembersihan daily gagal.")
        time.sleep(JEDA_PERIKSA)
