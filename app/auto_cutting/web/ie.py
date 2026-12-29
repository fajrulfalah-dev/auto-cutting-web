"""Halaman Projection: isi IE dari file IE, dan Dev yang kosong dari PFC, setelah namanya dicocokkan."""

import hashlib
import io
import logging
import os
import re

from flask import Blueprint, Response, jsonify, request

from ..galat import Salah
from ..layanan import analisa, daftar_ie
from ..nama import cocok_model, padat, sama_model
from ..pembaca import baca_ie
from ..penyimpanan import Bulan, baca_json, tulis_json
from ..proses import bandingkan_ie
from ..report import KOLOM_IE
from .konteks import simpanan

log = logging.getLogger(__name__)
rute = Blueprint("ie", __name__, url_prefix="/api/bulan")
TANDA = {k: t for t, k in KOLOM_IE.items()}


def _siap(b: str) -> tuple[Bulan, dict]:
    B = simpanan().bulan(b)
    S = analisa(simpanan(), B, daily=False)
    if not S["lpd"] or S["rep"] is None:
        raise Salah("Unggah LPD dan report acuan dulu di langkah File.")
    return B, S


def _tampil(S: dict) -> Response:
    """Semua model yang jalan beserta Dev dan IE tiap komponennya."""
    simpan, dev = simpanan().ie(), simpanan().dev()
    hasil = []
    for x in daftar_ie(S):
        komp = S["rep"].blok[x["model"]]["komp"]
        disimpan = simpan.get(sama_model(x["model"], simpan) or "")
        hasil.append(
            dict(
                x,
                sumber_dev=dev.get(sama_model(x["model"], dev) or "", {}).get("sumber"),
                sumber=disimpan["sumber"] if disimpan else None,
                komp=[dict(nama=c["nama"], dev=c["dev"], ie=TANDA.get(c.get("ie"), "")) for c in komp],
            )
        )
    return jsonify(model=hasil)


@rute.get("/<b>/ie")
def lihat_ie(b):
    with simpanan().kunci:
        return _tampil(_siap(b)[1])


@rute.post("/<b>/ie/baca")
def baca(b):
    """Baca file IE. Belum ada yang disimpan ke model."""
    B = simpanan().bulan(b)
    f = request.files.get("file")
    nama = os.path.basename((f.filename or "").replace("\\", "/")) if f else ""
    if not nama.lower().endswith((".xlsx", ".xlsm")):
        raise Salah("Pilih file Excel IE (.xlsx atau .xlsm).")
    isi = f.read()
    token = hashlib.md5(isi).hexdigest()
    try:
        varian = baca_ie(io.BytesIO(isi))
    except ValueError as e:
        raise Salah(str(e)) from e
    except Exception as e:
        log.exception("File IE gagal dibaca.")
        raise Salah(
            "File IE tidak bisa dibuka. Mungkin rusak, berpassword, atau terenkripsi. Buka di Excel, simpan ulang, lalu unggah lagi."
        ) from e
    with simpanan().kunci:
        path = B.path_ie(token, nama)
        with open(path, "wb") as g:
            g.write(isi)
        tulis_json(B.p("ie", token + ".json"), dict(nama=nama, file=os.path.basename(path), varian=varian))
    return jsonify(
        token=token,
        nama=nama,
        varian=[dict(sheet=v["sheet"], model=v["model"], artikel=v["artikel"]) for v in varian],
    )


def _varian(B: Bulan, q: dict) -> tuple[dict, dict]:
    """(catatan file, susunan mesin yang dipilih) dari token dan nomor varian."""
    token, n = str(q.get("token", "")), q.get("varian")
    d = baca_json(B.p("ie", token + ".json"), None) if re.fullmatch(r"[0-9a-f]{32}", token) else None
    if not d or type(n) is not int or not 0 <= n < len(d["varian"]):
        raise Salah("File IE tidak ditemukan. Unggah ulang filenya.")
    return d, d["varian"][n]


def _versi_lain(S: dict, blok: str, daftar: list[str]) -> list[str]:
    """Versi lain model ini (misalnya W) yang komponennya sama persis, jadi bisa diisi sekaligus."""
    nama = lambda m: {padat(c["nama"]) for c in S["rep"].blok[m]["komp"]}
    dasar = lambda m: re.sub(r"\b[MWUKJCI]\b", "", m)
    return [x for x in daftar if x != blok and nama(x) == nama(blok) and sama_model(dasar(x), [dasar(blok)])]


@rute.post("/<b>/ie/cocok")
def cocok(b):
    """Bandingkan nama di file IE dengan komponen satu model (bawaannya model yang tertulis di file)."""
    q = request.get_json()
    with simpanan().kunci:
        B, S = _siap(b)
        _, v = _varian(B, q)
        aktif = [x["model"] for x in daftar_ie(S)]
        di_file = cocok_model(v["model"], aktif) if v["model"] else []
        blok = q.get("model") or next(iter(di_file), None)
        if blok not in aktif:
            return jsonify(model=None, model_file=v["model"], baris=v["baris"])
        daftar = [c["nama"] for c in S["rep"].blok[blok]["komp"]]
        komp = bandingkan_ie(blok, daftar, v["baris"], simpanan().ie())
        for x, c in zip(komp, S["rep"].blok[blok]["komp"]):
            x.update(kini=TANDA.get(c.get("ie"), ""), dev=c["dev"])
        return jsonify(
            model=blok,
            model_file=v["model"],
            beda_model=blok not in di_file,
            baris=v["baris"],
            lewati=v["lewati"],
            komp=komp,
            ikut=[dict(model=x, pilih=x in di_file) for x in _versi_lain(S, blok, aktif)],
        )


@rute.post("/<b>/ie/simpan")
def simpan(b):
    """Simpan IE pilihan pengguna: tiap komponen memakai satu nama di file IE, tanda langsung, atau dikosongkan."""
    q = request.get_json()
    with simpanan().kunci:
        B, S = _siap(b)
        d, v = _varian(B, q)
        semua = simpanan().ie()
        _masukkan(S, semua, q, v["baris"], f'{d["nama"]} | {v["sheet"]}')
        simpanan().simpan_ie(semua)
        return _tampil(_siap(b)[1])


def _masukkan(S: dict, semua: dict, q: dict, baris: list[dict], sumber: str) -> None:
    """Tambahkan pilihan pengguna ke simpanan IE atau Dev, untuk model ini dan versi lain yang ikut dicentang."""
    aktif = [x["model"] for x in daftar_ie(S)]
    ikut = q.get("ikut")
    tujuan = [q.get("model"), *(ikut if isinstance(ikut, list) else [])]
    if any(m not in aktif for m in tujuan):
        raise Salah("Model ini tidak ada lagi di daftar. Muat ulang halaman.")
    komp = _pilihan(q.get("pilihan"), baris)
    for m in tujuan:
        ada = {padat(c["nama"]): c["nama"] for c in S["rep"].blok[m]["komp"]}
        baru = {ada[padat(k)]: isi for k, isi in komp.items() if padat(k) in ada}
        lama = semua.pop(sama_model(m, semua) or "", {}).get("komp", {})
        semua[m] = dict(sumber=sumber, komp=lama | baru)


def _pilihan(kiriman: list, baris: list[dict]) -> dict[str, list]:
    """Isian pengguna -> {komponen: [tanda, nama di file IE]}. Mesinnya diambil dari file, bukan dari browser."""
    if not isinstance(kiriman, list) or not kiriman:
        raise Salah("Belum ada komponen yang dipilih.")
    hasil = {}
    for c in kiriman:
        nama, ie, tanda = (c.get("nama"), c.get("ie"), c.get("tanda")) if isinstance(c, dict) else (None,) * 3
        if not isinstance(nama, str):
            raise Salah("Pilihan komponen tidak lengkap. Muat ulang halaman.")
        if type(ie) is int and 0 <= ie < len(baris):
            hasil[nama] = [baris[ie]["tanda"], baris[ie]["nama"]]
        elif ie is None and (tanda == "" or tanda in KOLOM_IE):
            hasil[nama] = [tanda, ""]
        else:
            raise Salah(f"Pilih mesin untuk {nama}.")
    return hasil


@rute.post("/<b>/ie/hapus")
def hapus(b):
    """Hapus IE yang disimpan untuk satu model, kembali ke IE di report acuan."""
    with simpanan().kunci:
        semua = simpanan().ie()
        semua.pop(sama_model(str(request.get_json().get("model", "")), semua) or "", None)
        simpanan().simpan_ie(semua)
        return _tampil(_siap(b)[1])


def _baris_pfc(B: Bulan, q: dict) -> tuple[str, list[dict]]:
    """(nama PDF, komponen yang mesinnya diketahui) dari PFC yang sudah dibaca lewat rute /pfc."""
    token = str(q.get("token", ""))
    d = baca_json(B.p("pfc", token + ".json"), None) if re.fullmatch(r"[0-9a-f]{32}", token) else None
    if not d:
        raise Salah("PFC tidak ditemukan. Unggah ulang filenya.")
    return d["nama"], [dict(nama=n, mesin=m or "", tanda=t) for n, _, t, m in d["komp"] if t in KOLOM_IE]


@rute.post("/<b>/dev/cocok")
def cocok_dev(b):
    """Bandingkan nama di PFC dengan komponen model yang Dev-nya masih kosong."""
    q = request.get_json()
    with simpanan().kunci:
        B, S = _siap(b)
        _, baris = _baris_pfc(B, q)
        kurang = [x["model"] for x in daftar_ie(S) if x["dev_kosong"]]
        blok = q.get("model")
        if blok not in kurang:
            raise Salah("Dev model ini sudah lengkap. Muat ulang halaman.")
        kosong = dict.fromkeys(c["nama"] for c in S["rep"].blok[blok]["komp"] if not c["dev"])
        return jsonify(
            model=blok,
            beda_model=False,
            baris=baris,
            lewati=[],
            komp=bandingkan_ie(blok, list(kosong), baris, simpanan().dev()),
            ikut=[dict(model=x, pilih=False) for x in _versi_lain(S, blok, kurang)],
        )


@rute.post("/<b>/dev/simpan")
def simpan_dev(b):
    """Simpan Dev dari PFC. Dev yang sudah ada di report tidak ikut berubah (lihat pasang_dev)."""
    q = request.get_json()
    with simpanan().kunci:
        B, S = _siap(b)
        nama, baris = _baris_pfc(B, q)
        semua = simpanan().dev()
        _masukkan(S, semua, q, baris, nama)
        if any(not t for isi in semua.values() for t, _ in isi["komp"].values()):
            raise Salah("Pilih OKC, Laser, atau Manual.")
        simpanan().simpan_dev(semua)
        return _tampil(_siap(b)[1])


@rute.post("/<b>/dev/hapus")
def hapus_dev(b):
    """Hapus Dev dari PFC untuk satu model, kembali ke Dev di report acuan."""
    with simpanan().kunci:
        semua = simpanan().dev()
        semua.pop(sama_model(str(request.get_json().get("model", "")), semua) or "", None)
        simpanan().simpan_dev(semua)
        return _tampil(_siap(b)[1])
