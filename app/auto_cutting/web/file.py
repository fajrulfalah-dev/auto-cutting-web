"""Langkah File: daftar bulan, unggah, baca, dan hapus file."""

import datetime as dt
import hashlib
import logging
import os
import re
import threading
import uuid
import zipfile

from flask import Blueprint, jsonify, request

from ..galat import Salah
from ..pembaca import baca_file
from ..pembersihan import bersihkan_memori
from ..penyimpanan import tulis_json
from .konteks import simpanan, tampil

log = logging.getLogger(__name__)
rute = Blueprint("file", __name__, url_prefix="/api/bulan")

EXCEL = (".xlsx", ".xlsm")
HASIL_BACA = ("jenis", "ket", "galat", "tgl", "luar")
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
    os.makedirs(simpanan().bulan(b).p("file"), exist_ok=True)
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
        with open(B.p("file", i + ext), "wb") as f:
            f.write(isi)
        waktu = dt.datetime.now().isoformat(timespec="seconds")
        B.s["file"].append(dict(id=i, nama=nama, ext=ext, md5=md5, jenis=None, waktu=waktu))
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
        catatan = dict(jenis=None, galat="File tidak bisa dibuka. Mungkin rusak atau berpassword.")
    with simpanan().kunci:
        B = simpanan().bulan(b)
        x = B.file(i)
        for k in HASIL_BACA:  # jangan sisakan hasil baca sebelumnya
            x.pop(k, None)
        x.update(catatan)
        B.simpan()
    return jsonify(catatan)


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
    return dict(jenis=jenis, tgl=tgl, ket=f'{len(d["baris"])} baris', luar=luar)


@rute.delete("/<b>/file/<i>")
def hapus_file(b, i):
    with simpanan().kunci:
        B = simpanan().bulan(b)
        x = B.file(i)
        B.s["file"].remove(x)
        B.simpan()
        for path in (B.path_asli(x), B.path_baca(x)):
            if os.path.exists(path):
                os.remove(path)
        return tampil(B)
