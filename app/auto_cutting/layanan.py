"""Layanan per bulan: gabungkan simpanan dengan tahap proses. Tidak bergantung pada Flask."""

import datetime as dt
import hashlib
import json
import os
from collections import Counter

from .aturan import GEDUNG
from .galat import Salah
from .keluaran import tulis_cek
from .nama import sama_model
from .pembersihan import bersihkan_memori
from .penyimpanan import Bulan, Penyimpanan
from .proses import isi_report, siapkan
from .report import Acuan, Report

KOLOM_FILE = ("id", "nama", "jenis", "ket", "galat", "waktu", "tgl", "luar", "asli_dihapus")


def sidik(simpanan: Penyimpanan, B: Bulan, path: str | None) -> str:
    """Tanda input, untuk tahu apakah hasil yang ada masih sesuai."""
    d = [
        [x["md5"] for x in B.s["file"] if x.get("jenis") not in (None, "PADANAN")],
        sorted(B.s["lewati"]),
        sorted(B.s["tunda"]),
        simpanan.kamus(),
        simpanan.pustaka(),
        os.path.basename(path or ""),
        int(os.path.getmtime(path)) if path else 0,
    ]
    return hashlib.md5(json.dumps(d, sort_keys=True).encode()).hexdigest()


def analisa(simpanan: Penyimpanan, B: Bulan, penuh: bool = False) -> dict:
    """Siapkan data bulan ini. penuh=True membuka file report utuh supaya bisa ditulis."""
    path, ringkasan, keterangan = simpanan.acuan(B)
    file_lpd = [x for x in B.s["file"] if x.get("jenis") == "LPD"]
    lpd = B.isi(file_lpd[-1])["lpd"] if file_lpd else {}
    daily = [(x["nama"], x["jenis"], B.isi(x)["baris"]) for x in B.s["file"] if x.get("jenis") in GEDUNG]
    rep = None
    if path:
        rep = Report(path) if penuh else Acuan(ringkasan)
    S = siapkan(B.b, lpd, rep, daily, simpanan.kamus(), simpanan.pustaka(), B.s["lewati"], B.s["tunda"])
    if len(file_lpd) > 1:
        S["warn"].append(
            (
                "File",
                f'Ada {len(file_lpd)} file LPD. Yang dipakai: {file_lpd[-1]["nama"]} (diunggah terakhir).',
                "",
            )
        )
    S["acuan"], S["acuan_path"] = keterangan, path
    S["lpd_file"] = file_lpd[-1]["nama"] if file_lpd else None
    return S


def ringkasan_bulan(simpanan: Penyimpanan, B: Bulan, simpan_hari: int) -> dict:
    """Semua yang dibutuhkan tampilan untuk satu bulan."""
    S = analisa(simpanan, B)
    R, hasil = S["rep"], B.s.get("hasil")
    siap = bool(S["lpd"]) and R is not None
    d = dict(
        bulan=B.b,
        file=[{k: x.get(k) for k in KOLOM_FILE} for x in reversed(B.s["file"])],
        acuan=S["acuan"],
        lpd=(dict(nama=S["lpd_file"], model=len(S["lpd"]), qty=sum(S["lpd"].values())) if S["lpd"] else None),
        simpan_hari=simpan_hari,
        gedung=GEDUNG,
        hari=S["hari"],
        ada={g: sorted(S["ada"][g]) for g in GEDUNG},
        siap=siap,
        jumlah_data=len(S["data"]),
        hasil=(dict(hasil, usang=hasil["sidik"] != sidik(simpanan, B, S["acuan_path"])) if hasil else None),
    )
    if siap:
        d.update(_rincian_siap(simpanan, S))
    return d


def _rincian_siap(simpanan: Penyimpanan, S: dict) -> dict:
    """Bagian tampilan yang baru ada setelah LPD dan report acuan lengkap."""
    R, lpd, pustaka = S["rep"], S["lpd"], simpanan.pustaka()

    def komponen(m: str) -> list[dict]:
        return [dict(nama=c["nama"], pcs=c["pcs"], dev=c["dev"]) for c in R.blok[m]["komp"]]

    terpakai = S["m2dc"].values()
    return dict(
        butuh=[dict(model=m, qty=lpd[m], sementara=R.ref.get(S["m2dc"].get(m))) for m in S["butuh"]],
        selesai=[dict(model=m, qty=lpd[m], sumber=pustaka[m]["sumber"], komp=komponen(m)) for m in S["baru"]],
        dilewati=[dict(model=m, qty=lpd[m], sementara=S["m2blok"].get(m)) for m in S["dilewati"]],
        blok=list(R.blok),
        baris=[x for x in R.baris if x not in terpakai and (sama_model(x, R.blok) or R.ref.get(x))],
        tanya=S["tanya"],
        tunda=S["tunda"],
        warn=S["warn"],
    )


def buat_report(simpanan: Penyimpanan, B: Bulan) -> None:
    """Buat report bulanan dan file Cek Data, lalu catat hasilnya di status bulan."""
    S = analisa(simpanan, B, penuh=True)
    if not S["lpd"] or S["rep"] is None:
        raise Salah("LPD atau report acuan belum ada.")
    if S["butuh"] or S["tanya"]:
        raise Salah("Masih ada model baru atau nama yang belum dijawab.")
    folder = B.p("hasil")
    os.makedirs(folder, exist_ok=True)
    tanda = sidik(simpanan, B, S["acuan_path"])
    f_report = isi_report(S, folder)
    f_cek = tulis_cek(S, folder)
    ringkasan_lama = B.p("hasil", "acuan.json")
    if os.path.exists(ringkasan_lama):
        os.remove(ringkasan_lama)
    n = Counter(h["a"] for h in S["hasil"])
    B.s["hasil"] = dict(
        report=os.path.basename(f_report),
        cek=os.path.basename(f_cek),
        rasio=S["rasio"],
        okc=n["OKC"],
        laser=n["Laser"],
        manual=n["Manual"],
        hijau=S["dc_baru"],
        warn=S["warn"],
        waktu=dt.datetime.now().isoformat(timespec="seconds"),
        sidik=tanda,
    )
    B.simpan()
    del S
    bersihkan_memori()
