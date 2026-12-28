"""Langkah Nama dan halaman Kamus."""

import io

from flask import Blueprint, jsonify, request, send_file

from ..galat import Salah
from ..keluaran import tulis_padanan
from ..layanan import analisa
from ..penyimpanan import id_nama
from .konteks import simpanan, tampil

rute = Blueprint("kamus", __name__, url_prefix="/api")


@rute.post("/bulan/<b>/nama")
def nama(b):
    """Simpan jawaban pengguna untuk nama yang belum dikenal."""
    with simpanan().kunci:
        B = simpanan().bulan(b)
        S = analisa(simpanan(), B)
        ada = {id_nama(v): v for v in S.get("tanya", []) + S.get("tunda", [])}
        baru = []
        for r in request.get_json().get("jawaban", []):
            k = id_nama(r)
            v = ada.get(k)
            if not v:
                continue
            B.s["tunda"] = [x for x in B.s["tunda"] if x != k]
            if r["aksi"] == "nanti":
                B.s["tunda"].append(k)
                continue
            padanan = [x for x in r.get("padanan", []) if x in v["daftar"]] if r["aksi"] == "ok" else []
            if r["aksi"] == "ok" and not padanan:
                raise Salah(f'Pilih padanan untuk {v["nama"]} dulu.')
            baru.append(
                dict(
                    jenis=v["jenis"],
                    model=v["model"],
                    nama=v["nama"],
                    padanan="; ".join(padanan),
                    ok="OK" if padanan else "ABAIKAN",
                    contoh=v["contoh"],
                )
            )
        simpanan().tambah_kamus(baru)
        B.simpan()
        return tampil(B)


@rute.get("/kamus")
def kamus():
    s = simpanan()
    return jsonify(
        nama=[dict(r, id=id_nama(r)) for r in s.kamus()],
        model=[dict(model=m, sumber=p["sumber"], jumlah=len(p["komp"])) for m, p in s.pustaka().items()],
    )


@rute.post("/kamus/hapus")
def hapus_kamus():
    q = request.get_json()
    s = simpanan()
    with s.kunci:
        if q.get("model"):
            pustaka = s.pustaka()
            pustaka.pop(q["model"], None)
            s.simpan_pustaka(pustaka)
        else:
            s.simpan_kamus([r for r in s.kamus() if id_nama(r) != q.get("id")])
    return kamus()


@rute.get("/kamus.xlsx")
def unduh_kamus():
    f = io.BytesIO()
    tulis_padanan(simpanan().kamus(), f)
    f.seek(0)
    return send_file(f, as_attachment=True, download_name="padanan_nama.xlsx")
