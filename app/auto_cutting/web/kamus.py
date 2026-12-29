"""Langkah Nama dan halaman Kamus."""

import io

from flask import Blueprint, jsonify, request, send_file

from ..galat import Salah
from ..keluaran import tulis_padanan
from ..layanan import analisa
from ..nama import padat
from ..penyimpanan import id_nama, id_tunda
from ..proses import cari_komponen
from .konteks import simpanan, tampil
from .model import DIUBAH, komponen_sah

rute = Blueprint("kamus", __name__, url_prefix="/api")


@rute.post("/bulan/<b>/nama")
def nama(b):
    """Simpan jawaban pengguna untuk nama yang belum dikenal."""
    with simpanan().kunci:
        B = simpanan().bulan(b)
        S = analisa(simpanan(), B)
        ada = {id_nama(v): v for v in S.get("tanya", []) + S.get("tunda", [])}
        pustaka, tambahan = simpanan().pustaka(), simpanan().tambahan()
        baru, ditambah = [], False
        for r in request.get_json().get("jawaban", []):
            k = id_nama(r)
            v = ada.get(k)
            if not v:
                continue
            if r["aksi"] == "lengkapi":  # namanya sendiri belum dijawab, jadi tetap ditanyakan atau ditunda
                _lengkapi(S, pustaka, tambahan, v, r)
                ditambah = True
                continue
            B.s["tunda"] = [x for x in B.s["tunda"] if x not in id_tunda(v)]
            if r["aksi"] == "nanti":
                B.s["tunda"].append(k)
                continue
            if r["aksi"] == "tambah":
                baru += _tambah_komponen(S, pustaka, tambahan, v, r)
                ditambah = True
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
        if ditambah:
            simpanan().simpan_pustaka(pustaka)
            simpanan().simpan_tambahan(tambahan)
        simpanan().tambah_kamus(baru)
        B.simpan()
        return tampil(B)


def _tambah_komponen(S: dict, pustaka: dict, tambahan: dict, v: dict, r: dict) -> list[dict]:
    """Tambah komponen untuk satu nama di daily. Hasil: isi kamus yang perlu ditambahkan."""
    blok = v["model"]
    nama = _masukkan(S, pustaka, tambahan, v, r.get("komponen") or {}, "Komponen baru")
    daftar = [c["nama"] for c in S["rep"].blok[blok]["komp"]]
    if cari_komponen(S, blok, v["nama"], daftar) == [len(daftar) - 1]:
        return []  # namanya sudah cocok sendiri
    return [dict(jenis="KOMPONEN", model=blok, nama=v["nama"], padanan=nama, ok="OK", contoh=v["contoh"])]


def _lengkapi(S: dict, pustaka: dict, tambahan: dict, v: dict, r: dict) -> None:
    """Tambah beberapa komponen sekaligus, misalnya yang kurang menurut PFC."""
    komponen = r.get("komponen")
    if not isinstance(komponen, list) or not komponen or not all(isinstance(c, dict) for c in komponen):
        raise Salah("Pilih komponen yang mau ditambahkan.")
    for c in komponen:
        _masukkan(S, pustaka, tambahan, v, c, "Komponen dari PFC")


def _masukkan(S: dict, pustaka: dict, tambahan: dict, v: dict, komponen: dict, lokasi: str) -> str:
    """Masukkan satu komponen ke daftar model. Komponen yang sudah ada tidak diubah. Hasil: namanya.

    Model baru: masuk ke pustaka, jadi bisa disunting di langkah Model baru.
    Model yang sudah ada di report acuan: masuk ke komponen tambahan.
    """
    if v["jenis"] != "KOMPONEN":
        raise Salah("Komponen hanya bisa ditambahkan ke model yang sudah dikenal.")
    nama, pcs, dev = komponen_sah(komponen, lokasi)
    if ";" in nama:  # pemisah antarpadanan di kamus
        raise Salah("Nama komponen tidak boleh memakai titik koma.")
    blok = v["model"]
    daftar = [c["nama"] for c in S["rep"].blok[blok]["komp"]]
    kembar = next((x for x in daftar if padat(x) == padat(nama)), None)
    if kembar:
        raise Salah(f"{kembar} sudah ada di {blok}. Pilih dari daftar.")
    if blok in S["baru"]:
        p = pustaka[blok]
        p["komp"].append([nama, pcs, dev])
        if p.get("ie"):
            p["ie"].append(None)
        p["sumber"] = p["sumber"].removesuffix(DIUBAH) + DIUBAH
    else:
        tambahan.setdefault(blok, []).append([nama, pcs, dev])
    S["rep"].tambah_komponen(blok, nama, pcs, dev)
    return nama


@rute.get("/kamus")
def kamus():
    s = simpanan()
    return jsonify(
        nama=[dict(r, id=id_nama(r)) for r in s.kamus()],
        tambahan=[
            dict(model=m, nama=nama, pcs=pcs, dev=dev)
            for m, daftar in s.tambahan().items()
            for nama, pcs, dev in daftar
        ],
        model=[dict(model=m, sumber=p["sumber"], jumlah=len(p["komp"])) for m, p in s.pustaka().items()],
    )


@rute.post("/kamus/hapus")
def hapus_kamus():
    q = request.get_json()
    s = simpanan()
    with s.kunci:
        if q.get("komponen"):
            isi = s.tambahan()
            isi[q.get("model")] = [c for c in isi.get(q.get("model"), []) if c[0] != q["komponen"]]
            s.simpan_tambahan({m: daftar for m, daftar in isi.items() if daftar})
        elif q.get("model"):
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
