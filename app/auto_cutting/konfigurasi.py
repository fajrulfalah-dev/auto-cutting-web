"""Konfigurasi aplikasi dari environment dan file pengaturan.env."""

import logging
import os
from dataclasses import dataclass

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Konfigurasi:
    """Pengaturan yang tidak berubah selama aplikasi berjalan."""

    data_dir: str
    password: str = ""  # kosong = dibuat acak dan disimpan di folder data
    host: str = "0.0.0.0"
    port: int = 8080
    max_upload_mb: int = 500
    https: bool = False
    simpan_hari: int = 30  # 0 = Excel daily asli tidak pernah dihapus


def muat_env(path: str) -> None:
    """Isi os.environ dari file KUNCI=nilai. Environment yang sudah ada tidak ditimpa."""
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8-sig") as f:
        for baris in f:
            baris = baris.strip()
            if baris and not baris.startswith("#") and "=" in baris:
                k, v = baris.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


def _hari_simpan() -> int:
    t = (os.environ.get("HAPUS_DAILY_HARI") or "30").strip()
    if not t.isdigit():
        log.warning('HAPUS_DAILY_HARI="%s" bukan angka, penghapusan otomatis dimatikan.', t)
        return 0
    return int(t)


def muat_konfigurasi(akar: str) -> Konfigurasi:
    """Baca pengaturan.env di folder akar, lalu susun konfigurasinya."""
    muat_env(os.path.join(akar, "pengaturan.env"))
    env = os.environ.get
    return Konfigurasi(
        data_dir=os.path.abspath(os.path.join(akar, env("DATA_DIR") or "data")),
        password=env("APP_PASSWORD") or "",
        host=env("HOST") or "0.0.0.0",
        port=int(env("PORT") or 8080),
        max_upload_mb=int(env("MAX_UPLOAD_MB") or 500),
        https=(env("HTTPS") or "").lower() in ("1", "ya", "true"),
        simpan_hari=_hari_simpan(),
    )
