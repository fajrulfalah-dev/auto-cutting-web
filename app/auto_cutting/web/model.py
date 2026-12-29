"""Langkah Model baru: isi komponen dari PFC, samakan, pakai nama lain, atau lewati."""

import hashlib
import logging
import os
import re

from flask import Blueprint, abort, jsonify, request

from ..galat import Salah
from ..layanan import analisa
from ..nama import cocok_komp, kosong, padat, sama_model, saran, teks, urai_komp
from ..pembaca import baca_pfc
from ..penyimpanan import Bulan, baca_json, tulis_json
from .konteks import simpanan, tampil

log = logging.getLogger(__name__)
DEV = ("OKC", "Laser", "Manual")
DIUBAH = " (diubah manual)"
rute = Blueprint("model", __name__, url_prefix="/api/bulan")


@rute.post("/<b>/pfc")
def pfc(b):
    """Baca PFC dan kembalikan komponennya untuk dicek dulu, belum disimpan ke model.

    Kalau `model` dikirim (langkah Nama), tiap komponen dibandingkan dengan daftar model itu.
    """
    B = simpanan().bulan(b)
    f = request.files.get("file")
    if not f or not (f.filename or "").lower().endswith(".pdf"):
        raise Salah("Pilih file PDF.")
    isi = f.read()
    token = hashlib.md5(isi).hexdigest()  # PDF yang sama selalu memakai file yang sama
    nama = os.path.basename(f.filename.replace("\\", "/"))
    with simpanan().kunci:
        path = B.path_pfc(token, nama)
        with open(path, "wb") as g:  # selalu ditulis: salinan lama bisa sudah dienkripsi DRM di server
            g.write(isi)
    try:
        terlewat = []
        komp = baca_pfc(path, terlewat)
    except ValueError as e:
        os.remove(path)
        raise Salah(str(e)) from e
    except Exception as e:
        os.remove(path)
        log.exception("PFC gagal dibaca.")
        raise Salah("PDF tidak bisa dibuka. Mungkin rusak atau berpassword.") from e
    tulis_json(B.p("pfc", token + ".json"), dict(nama=nama, komp=komp, pdf=os.path.basename(path)))
    isi_pfc = [dict(nama=a, pcs=n, dev=d, mesin=m) for a, n, d, m in komp]
    if request.form.get("model"):
        with simpanan().kunci:
            rep = analisa(simpanan(), simpanan().bulan(b))["rep"]
        blok = rep.blok.get(request.form["model"]) if rep else None
        if not blok:
            raise Salah("Model ini tidak ada lagi di daftar. Muat ulang halaman.")
        _bandingkan(isi_pfc, [c["nama"] for c in blok["komp"]], request.form.get("daily", ""))
    return jsonify(token=token, nama=nama, komp=isi_pfc, terlewat=terlewat)


def _bandingkan(isi_pfc: list[dict], daftar: list[str], daily: str) -> None:
    """Tandai komponen PFC: `ada` (sudah di daftar model), `mirip` (perlu dicek), `cocok` (nama di daily)."""
    daftar = list(daftar)
    for c in isi_pfc:
        c["nama"] = c["nama"].replace(";", ",")  # titik koma adalah pemisah di kamus
        c["ada"] = next(
            (x for x in daftar if padat(x) == padat(c["nama"]) or urai_komp(x) == urai_komp(c["nama"])), None
        )
        c["mirip"] = "" if c["ada"] else saran(c["nama"], daftar, urai_komp)
        c["cocok"] = not c["ada"] and bool(cocok_komp(daily, [c["nama"]]))
    # komponen yang tertulis dua kali di PFC cukup ditawarkan sekali
    baru = []
    for c in isi_pfc:
        if not c["ada"]:
            c["ada"] = next((x for x in baru if padat(x) == padat(c["nama"])), None)
            baru.append(c["nama"])


@rute.post("/<b>/model")
def model(b):
    q = request.get_json()
    m = q.get("model")
    with simpanan().kunci:
        B = simpanan().bulan(b)
        S = analisa(simpanan(), B)
        if S["rep"] is None or m not in S["lpd"]:
            raise Salah("Model ini tidak ada di LPD bulan ini. Muat ulang halaman.")
        aksi = AKSI.get(q.get("aksi"))
        if aksi is None:
            abort(400)
        pustaka = simpanan().pustaka()
        aksi(B, S, pustaka, m, q)
        simpanan().simpan_pustaka(pustaka)
        B.simpan()
        return tampil(B)


def komponen_sah(c: dict, lokasi: str, boleh_tanpa_dev: bool = False) -> list:
    """Periksa satu komponen isian pengguna -> [nama, pcs, dev]. lokasi = awalan pesan kesalahan."""
    nama, pcs, dev = teks(c.get("nama")), str(c.get("pcs", "")), c.get("dev") or None
    if kosong(nama) or len(nama) > 100:
        raise Salah(f"{lokasi}: isi nama komponen, paling panjang 100 huruf.")
    if not re.fullmatch(r"[1-9]\d?", pcs):
        raise Salah(f"{lokasi} ({nama}): pcs harus angka bulat 1 sampai 99.")
    if dev not in DEV and (dev or not boleh_tanpa_dev):
        raise Salah(f"{lokasi} ({nama}): pilih Dev OKC, Laser, atau Manual.")
    return [nama, int(pcs), dev]


def _susun_komponen(kiriman: list, semula: list, ie: list | None) -> tuple[list, list | None]:
    """Daftar komponen yang disunting pengguna -> (komp, ie).

    Tiap baris membawa `asal`, yaitu nomor barisnya di daftar semula (kosong kalau baris baru),
    supaya IE tetap menempel di komponennya walaupun baris lain dihapus.
    """
    if not isinstance(kiriman, list) or not kiriman:
        raise Salah("Daftar komponen tidak boleh kosong.")
    komp, ie_baru = [], []
    for n, c in enumerate(kiriman, 1):
        if not isinstance(c, dict):
            abort(400)
        asal = c.get("asal")
        if type(asal) is not int or not 0 <= asal < len(semula):
            asal = None
        komp.append(komponen_sah(c, f"Baris {n}", asal is not None and not semula[asal][2]))
        ie_baru.append(ie[asal] if ie and asal is not None else None)
    return komp, ie_baru if any(ie_baru) else None


# Setiap aksi mengubah B (status bulan) dan pustaka; penyimpanannya dilakukan di model().
def _batal(B: Bulan, S: dict, pustaka: dict, m: str, q: dict) -> None:
    pustaka.pop(m, None)
    B.batal_lewati(m)


def _lewati(B: Bulan, S: dict, pustaka: dict, m: str, q: dict) -> None:
    B.s["lewati"] = sorted({*B.s["lewati"], m})


def _pakai_pfc(B: Bulan, S: dict, pustaka: dict, m: str, q: dict) -> None:
    """Dev dari PFC, IE dikosongkan. Bisa sekaligus untuk model lain yang memakai PFC sama."""
    token = str(q.get("token", ""))
    d = baca_json(B.p("pfc", token + ".json"), None) if re.fullmatch(r"[0-9a-f]{32}", token) else None
    if not d:
        raise Salah("PFC tidak ditemukan. Unggah ulang PDF-nya.")
    komp, sumber = [c[:3] for c in d["komp"]], "PFC: " + d["nama"]
    if q.get("komp") is not None:  # daftar yang sudah disunting sebelum disimpan
        baru, _ = _susun_komponen(q["komp"], komp, None)
        if baru != komp:
            komp, sumber = baru, sumber + DIUBAH
    ikut = [y for y in q.get("ikut", []) if y in S["butuh"] or y in S["dilewati"]]
    for x in [m, *ikut]:
        pustaka[x] = dict(komp=komp, ie=None, sumber=sumber)
        B.batal_lewati(x)


def _ubah(B: Bulan, S: dict, pustaka: dict, m: str, q: dict) -> None:
    """Ubah, tambah, atau hapus komponen model baru yang sudah disimpan. IE tidak berubah."""
    if m not in S["baru"]:
        raise Salah("Hanya model baru yang komponennya bisa diubah di sini.")
    p = pustaka[m]
    if q.get("semula") != [[a, n, d or ""] for a, n, d in p["komp"]]:
        raise Salah("Komponen model ini baru saja diubah orang lain. Muat ulang halaman, lalu coba lagi.")
    komp, ie = _susun_komponen(q.get("komp"), p["komp"], p.get("ie"))
    if komp != p["komp"]:
        pustaka[m] = dict(komp=komp, ie=ie, sumber=p["sumber"].removesuffix(DIUBAH) + DIUBAH)


def _samakan(B: Bulan, S: dict, pustaka: dict, m: str, q: dict) -> None:
    """Salin komponen, Dev, dan IE dari model lain. Modelnya tetap terpisah."""
    blok = S["rep"].blok.get(q.get("dari"))
    if not blok:
        raise Salah("Pilih model dari daftar.")
    pustaka[m] = dict(
        komp=[[c["nama"], c["pcs"] or 2, c["dev"]] for c in blok["komp"]],
        ie=[c.get("ie") for c in blok["komp"]],
        sumber="Disamakan dengan " + blok["nama"],
    )
    B.batal_lewati(m)


def _beda_nama(B: Bulan, S: dict, pustaka: dict, m: str, q: dict) -> None:
    """Model yang sama dengan penulisan berbeda di report; dicatat di kamus."""
    R, n = S["rep"], q.get("nama")
    if n not in R.baris:
        raise Salah("Pilih nama dari daftar.")
    if n in S["m2dc"].values() and S["m2dc"].get(m) != n:
        raise Salah(f"{n} sudah dipakai model LPD lain. Pakai pilihan samakan.")
    if not (sama_model(n, R.blok) or R.ref.get(n)):
        raise Salah(f"{n} tidak punya blok komponen di report.")
    simpanan().tambah_kamus([dict(jenis="MODEL LPD", model="", nama=m, padanan=n, ok="OK", contoh="LPD")])


AKSI = dict(batal=_batal, lewati=_lewati, pfc=_pakai_pfc, ubah=_ubah, samakan=_samakan, beda=_beda_nama)
