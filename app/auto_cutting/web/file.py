"""Langkah File: daftar bulan, unggah, baca, dan hapus file."""

import datetime as dt
import hashlib
import logging
import os
import re
import threading
import uuid
import zipfile

from flask import Blueprint, abort, jsonify, request

from ..aturan import GEDUNG
from ..galat import Salah
from ..pembaca import baca_file
from ..pembersihan import bersihkan_memori
from ..penyimpanan import Bulan, tulis_json
from .konteks import simpanan, tampil

log = logging.getLogger(__name__)
rute = Blueprint("file", __name__, url_prefix="/api/bulan")

EXCEL = (".xlsx", ".xlsm")
HASIL_BACA = ("jenis", "ket", "galat", "tgl", "luar")
TAK_TERBUKA = "File tidak bisa dibuka. Mungkin rusak atau berpassword."
MAKS_ISI_ZIP = 1000
MAKS_UKURAN_ZIP = 2 * 1024**3
_berat = threading.Semaphore(1)  # file besar dibaca satu per satu supaya memori hemat


@rute.get("")
def daftar_bulan():
    s = simpanan()
    return jsonify(
        [dict(bulan=b, rasio=(s.bulan(b).s.get("hasil") or {}).get("rasio")) for b in s.semua_bulan()]
    )


@rute.get("/<b>")
def lihat(b):
    with simpanan().kunci:
        return tampil(simpanan().bulan(b))


@rute.post("/<b>/unggah")
def unggah(b):
    baru, tolak = [], []
    for f in request.files.getlist("file"):
        if (f.filename or "").lower().endswith(".zip"):
            _terima_zip(b, f, baru, tolak)
        else:
            _terima(b, f.filename or "tanpa nama", f.read(), baru, tolak)
    return jsonify(baru=baru, tolak=tolak)


def _terima_zip(b: str, f, baru: list, tolak: list) -> None:
    """Terima semua file di dalam satu ZIP."""
    try:
        with zipfile.ZipFile(f.stream) as z:
            info = [i for i in z.infolist() if not i.is_dir() and "__MACOSX" not in i.filename]
            if len(info) > MAKS_ISI_ZIP or sum(i.file_size for i in info) > MAKS_UKURAN_ZIP:
                tolak.append(f"{f.filename}: ZIP terlalu besar.")
                return
            for i in info:
                _terima(b, i.filename, z.read(i), baru, tolak)
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError):
        tolak.append(f"{f.filename}: ZIP rusak atau berpassword.")


def _terima(b: str, nama: str, isi: bytes, baru: list, tolak: list) -> None:
    """Simpan satu file Excel. Yang tidak bisa dipakai dicatat di `tolak`."""
    nama = re.sub(r"[\x00-\x1f]", "", nama.replace("\\", "/").split("/")[-1])[:180]
    ext = os.path.splitext(nama)[1].lower()
    if nama.startswith(("~$", "._")):  # file sementara Excel dan macOS
        return
    if ext == ".pdf":
        tolak.append(f"{nama}: PFC diunggah di langkah Model baru.")
        return
    if ext == ".xls":
        tolak.append(f"{nama}: simpan ulang sebagai .xlsx.")
        return
    if ext not in EXCEL:
        tolak.append(f"{nama}: jenis file ini tidak dipakai.")
        return
    md5 = hashlib.md5(isi).hexdigest()
    with simpanan().kunci:
        B = simpanan().bulan(b)
        sama = next((x for x in B.s["file"] if x["md5"] == md5), None)
        if sama:
            tolak.append(f'{nama}: isinya sama persis dengan {sama["nama"]}.')
            return
        i = uuid.uuid4().hex
        waktu = dt.datetime.now().isoformat(timespec="seconds")
        x = dict(id=i, nama=nama, ext=ext, md5=md5, jenis=None, waktu=waktu)
        x["path"] = B.siapkan_tempat(x)
        with open(B.path_asli(x), "wb") as f:
            f.write(isi)
        B.s["file"].append(x)
        B.simpan()
    baru.append(dict(id=i, nama=nama))


@rute.post("/<b>/baca/<i>")
def baca(b, i):
    B = simpanan().bulan(b)
    x = B.file(i)
    if not os.path.exists(B.path_asli(x)):
        raise Salah("File aslinya sudah tidak ada di server. Unggah ulang kalau perlu dibaca lagi.")
    try:
        with _berat:
            try:
                d = baca_file(B.path_asli(x))
            finally:
                bersihkan_memori()
        catatan = _catat_isi(b, d)
        if d["jenis"] != "PADANAN":
            tulis_json(B.path_baca(x), d)
    except ValueError as e:
        catatan = dict(jenis=None, galat=str(e))
    except Exception:
        log.exception("File %s gagal dibaca.", i)
        catatan = dict(jenis=None, galat=TAK_TERBUKA)
    with simpanan().kunci:
        B = simpanan().bulan(b)
        x = B.file(i)
        for k in HASIL_BACA:  # jangan sisakan hasil baca sebelumnya
            x.pop(k, None)
        x.update(catatan)
        B.simpan()
        B.rapikan(x)  # pindah dari Belum terbaca ke folder jenisnya
        return jsonify(**catatan, **_buang_duplikat(B, x))


def _buang_duplikat(B: Bulan, x: dict) -> dict:
    """Setelah x dibaca, hapus duplikatnya. Yang datanya berbeda tidak pernah dihapus.

    duplikat: datanya sama dengan file yang diunggah lebih dulu, jadi yang belakangan dibuang.
    diganti: file lama bernama sama yang tidak bisa dibuka (terenkripsi), karena x sudah terbaca.
    """
    isi = {"LPD": "lpd", **dict.fromkeys(GEDUNG, "baris")}.get(x["jenis"])
    data = (B.isi(x) or {}).get(isi) if isi else None
    if isi == "baris" and not any(y["mesin"] for y in data or []):
        data = None  # daily tanpa auto cutting: shift 1 dan 2 terlihat sama, padahal bukan duplikat
    sama = [
        y
        for y in B.s["file"]
        if data and y.get("jenis") == x["jenis"] and (y is x or (B.isi(y) or {}).get(isi) == data)
    ]
    urutan = B.s["file"].index(x)
    rusak = [
        y
        for y in B.s["file"][:urutan]
        if x["jenis"] and y.get("galat") == TAK_TERBUKA and y["nama"].lower() == x["nama"].lower()
    ]
    catatan = {}
    if len(sama) > 1:
        catatan["duplikat"] = dict(asli=sama[0]["nama"], dibuang=[y["nama"] for y in sama[1:]])
    if rusak:
        catatan["diganti"] = [y["nama"] for y in rusak]
    if catatan:
        _hapus(B, sama[1:] + rusak)
    return catatan


def _catat_isi(b: str, d: dict) -> dict:
    """Keterangan singkat isi file untuk daftar file. Padanan langsung masuk ke kamus."""
    jenis = d["jenis"]
    if jenis == "LPD":
        return dict(jenis=jenis, ket=f'{len(d["lpd"])} model')
    if jenis == "REPORT":
        a = d["acuan"]
        return dict(jenis=jenis, ket=f'Sheet {a["nama_bulan"]}, {len(a["blok"])} blok model')
    if jenis == "PADANAN":
        dipakai = [r for r in d["padanan"] if r["ok"] == "ABAIKAN" or (r["ok"] == "OK" and r["padanan"])]
        with simpanan().kunci:
            n = simpanan().tambah_kamus(dipakai)
        return dict(jenis=jenis, ket=f"{n} nama masuk ke kamus")
    tgl = sorted({y["tgl"] for y in d["baris"] if y["tgl"]})
    luar = bool(tgl) and not any(t.startswith(b) for t in tgl)
    n = sum(bool(y["mesin"]) for y in d["baris"])
    return dict(jenis=jenis, tgl=tgl, ket=f"{n} baris" if n else "Tidak ada OKC atau Laser", luar=luar)


@rute.delete("/<b>/file/<i>")
def hapus_file(b, i):
    with simpanan().kunci:
        B = simpanan().bulan(b)
        file = [B.file(i)]
        _pastikan_terhapus(file, _hapus(B, file))
        return tampil(B)


@rute.post("/<b>/hapus")
def hapus_banyak(b):
    """Hapus beberapa file sekaligus. File yang sudah tidak ada dilewati."""
    pilihan = request.get_json().get("id")
    if not isinstance(pilihan, list):
        abort(400)
    with simpanan().kunci:
        B = simpanan().bulan(b)
        file = [x for x in B.s["file"] if x["id"] in pilihan]
        _pastikan_terhapus(file, _hapus(B, file))
        return tampil(B)


def _hapus(B: Bulan, file: list[dict]) -> list[str]:
    """Hapus file asli, hasil baca, dan catatannya. Hasil: nama yang gagal karena sedang dipakai."""
    gagal = []
    for x in file:
        try:
            for path in (B.path_asli(x), B.path_baca(x)):
                if os.path.exists(path):
                    os.remove(path)
        except OSError:
            log.exception("File %s gagal dihapus.", x["id"])
            gagal.append(x["nama"])
            continue
        B.s["file"].remove(x)
    B.simpan()
    return gagal


def _pastikan_terhapus(file: list[dict], gagal: list[str]) -> None:
    if gagal:
        raise Salah(
            f"{len(file) - len(gagal)} file terhapus, {len(gagal)} gagal karena sedang dipakai: "
            f"{', '.join(gagal[:3])}{' dan lainnya' if len(gagal) > 3 else ''}. Coba lagi sebentar."
        )
