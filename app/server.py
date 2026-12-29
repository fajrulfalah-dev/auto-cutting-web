"""Titik masuk server web Auto Cutting. Jalankan: python app/server.py"""

import logging
import os
import threading

from waitress import serve

from auto_cutting.konfigurasi import muat_konfigurasi
from auto_cutting.pembersihan import jaga_kebersihan
from auto_cutting.web import buat_aplikasi

AKAR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("waitress").setLevel(logging.WARNING)
    konfig = muat_konfigurasi(AKAR)
    app = buat_aplikasi(konfig)
    konteks = app.extensions["auto_cutting"]

    terisi = konteks.simpanan.isi_kamus_awal(os.path.join(AKAR, "app", "kamus_awal.json"))
    if terisi:
        print(f"Kamus nama diisi dengan {terisi} nama bawaan.", flush=True)

    alamat = "localhost" if konfig.host == "0.0.0.0" else konfig.host
    print(
        f"Auto Cutting Ratio Recap berjalan di http://{alamat}:{konfig.port}\n"
        f"Data disimpan di {konfig.data_dir}",
        flush=True,
    )
    if konteks.password_acak:
        lokasi = os.path.join(konfig.data_dir, "password.txt")
        print(f"Password: {konteks.password}   (tersimpan di {lokasi})", flush=True)
    if konfig.simpan_hari:
        print(f"Excel daily asli dihapus {konfig.simpan_hari} hari setelah bulan berakhir.", flush=True)
    else:
        print("Excel daily asli tidak pernah dihapus otomatis.", flush=True)

    threading.Thread(target=jaga_kebersihan, args=(konteks.simpanan, konfig.simpan_hari), daemon=True).start()
    serve(
        app,
        host=konfig.host,
        port=konfig.port,
        threads=8,
        channel_timeout=600,
        max_request_body_size=app.config["MAX_CONTENT_LENGTH"],
    )


if __name__ == "__main__":
    main()
