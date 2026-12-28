"""Langkah Model baru: isi komponen dari PFC, samakan, pakai nama lain, atau lewati."""

import logging
import os
import re
import uuid

from flask import Blueprint, abort, jsonify, request

from ..galat import Salah
from ..layanan import analisa
from ..nama import sama_model
from ..pembaca import baca_pfc
from ..penyimpanan import Bulan, baca_json, tulis_json
from .konteks import simpanan, tampil

log = logging.getLogger(__name__)
rute = Blueprint("model", __name__, url_prefix="/api/bulan")


@rute.post("/<b>/pfc")
def pfc(b):
    """Baca PFC dan kembalikan komponennya untuk dicek dulu, belum disimpan ke model."""
    B = simpanan().bulan(b)
    f = request.files.get("file")
    if not f or not (f.filename or "").lower().endswith(".pdf"):
        raise Salah("Pilih file PDF.")
    token = uuid.uuid4().hex
    os.makedirs(B.p("pfc"), exist_ok=True)
    path = B.p("pfc", token + ".pdf")
    f.save(path)
    try:
        komp = baca_pfc(path)
    except ValueError as e:
        os.remove(path)
        raise Salah(str(e)) from e
    except Exception as e:
        os.remove(path)
        log.exception("PFC gagal dibaca.")
        raise Salah("PDF tidak bisa dibuka. Mungkin rusak atau berpassword.") from e
    nama = os.path.basename(f.filename.replace("\\", "/"))
    tulis_json(B.p("pfc", token + ".json"), dict(nama=nama, komp=komp))
    return jsonify(token=token, nama=nama, komp=[dict(nama=a, pcs=n, dev=d, mesin=m) for a, n, d, m in komp])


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
    ikut = [y for y in q.get("ikut", []) if y in S["butuh"] or y in S["dilewati"]]
    for x in [m, *ikut]:
        pustaka[x] = dict(komp=[c[:3] for c in d["komp"]], ie=None, sumber="PFC: " + d["nama"])
        B.batal_lewati(x)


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


AKSI = dict(batal=_batal, lewati=_lewati, pfc=_pakai_pfc, samakan=_samakan, beda=_beda_nama)
