"""Pembaca daily Gedung A, C, D, E, dan H."""

import re

from openpyxl import Workbook

from ..aturan import MESIN_OKC
from ..nama import angka, kosong, padat, teks
from .lembar import Sheet, tanggal

SHEET_C = "COMELZLASER"  # Gedung C: COMELZ&LASER atau COMELZ LASER, dibandingkan tanpa spasi dan tanda baca

KOLOM_DATA = {"TANGGAL", "MC", "MODEL", "COMPONENT", "HASIL"}  # Gedung D, sheet DATA

H_MODEL = {"MODEL"}

H_KOMP = {"KOMPONEN", "COMPONENT"}


def baca_tabel(sh, mesin_awal, kol_hasil, mesin_dari=None):
    """Cari semua header MODEL+KOMPONEN(+HASIL) lalu ambil barisnya. Hasil: list dict."""
    out = []
    tgl = None
    mesin = mesin_awal
    r = 1
    header = []
    for r in range(1, sh.maxr + 1):
        for k in range(1, sh.maxc + 1):
            v = sh.g(r, k)
            if v is None:
                continue
            t = teks(v).upper()
            if not header or t.startswith(("TGL", "DATE", "LAPORAN", "DAILY")):
                d = tanggal(v)
                if d and not tgl:
                    tgl = d
            if t.startswith(("TGL", "DATE", "LAPORAN", "DAILY")):
                for b in header:  # judul tabel berikutnya di kolom yang sama
                    if b.get("sebelah") and b["no"] <= k <= (b["h"] or b["k"]):
                        b["aktif"] = False
            if t.startswith("SUMMARY"):
                return out  # rekap di bawah tabel (Gedung H) jangan ikut terbaca
            if t.startswith(("DAILY", "LAPORAN", "HASIL TARGET")):
                if "LASER" in t:
                    mesin = "LASER"
                elif re.search(r"WIN\s*G?\s*WING|WING.?WING", t):
                    mesin = "WINWINGS"
                elif "GBOS" in t:
                    mesin = "GBOS"
                elif "COMELZ" in t:
                    mesin = "COMELZ"
        baru = []
        for k in range(1, sh.maxc + 1):
            if teks(sh.g(r, k)).upper() in H_MODEL:
                kk = next((j for j in range(k + 1, k + 6) if teks(sh.g(r, j)).upper() in H_KOMP), None)
                if not kk:
                    continue
                kh = next(
                    (
                        j
                        for j in range(kk + 1, sh.maxc + 1)
                        if teks(sh.g(r, j)).upper().startswith(kol_hasil)
                        and teks(sh.g(r, j)).upper() not in H_MODEL
                    ),
                    None,
                )
                baru.append(
                    dict(
                        m=k, k=kk, h=kh, no=max(1, k - 1), aktif=True, lm=None, lk=None, mesin=mesin, mc=None
                    )
                )
        if baru:
            for b in baru:  # kolom hasil tidak boleh milik tabel sebelah
                lain = [x["m"] for x in baru if x["m"] > b["m"]]
                if b["h"] and lain and b["h"] > min(lain):
                    b["h"] = None
            # tabel di sebelahnya bisa belum selesai (shift pagi dan malam tidak sejajar), jadi tetap dibaca
            sebelah = [
                b
                for b in header
                if b["aktif"]
                and all((b["h"] or b["k"]) < x["no"] or (x["h"] or x["k"]) < b["no"] for x in baru)
            ]
            for b in sebelah:
                b["sebelah"] = True
            header = sebelah + baru
        for b in header:
            if not b["aktif"] or b in baru:
                continue
            kiri = [teks(sh.g(r, j)).upper() for j in range(max(1, b["m"] - 6), b["m"])]
            dekat = teks(sh.g(r, b["no"])).upper()
            if dekat.startswith(("TOTAL", "GRAND", "SUMMARY", "SHIFT")) or (
                len(header) == 1 and any(x.startswith(("TOTAL", "GRAND", "SUMMARY")) for x in kiri)
            ):
                b["aktif"] = False
                continue
            if mesin_dari and sh.g(r, mesin_dari):
                b["mc"] = teks(sh.g(r, mesin_dari)).upper()
            m, kp = sh.g(r, b["m"]), sh.g(r, b["k"])
            h = sh.g(r, b["h"]) if b["h"] else None
            if teks(m).startswith("#") or teks(kp).startswith("#"):
                continue
            hidden = sh.sembunyi or r in sh.baris_h
            # baris tanpa model & komponen: hanya di GBOS berarti lanjutan baris atas, selain itu baris total
            if kosong(m) and kosong(kp) and (b["mesin"] != "GBOS" or not angka(h)):
                continue
            if mesin_dari and kosong(m):  # Gedung H: tiap baris punya model sendiri
                if b["h"] and angka(h) and not kosong(kp):
                    out.append(
                        dict(
                            tgl=tgl,
                            mesin=b["mesin"],
                            model="",
                            komp=teks(kp),
                            qty=angka(h),
                            baris=r,
                            hidden=hidden,
                            qty_ada=True,
                        )
                    )
                continue
            if not kosong(m):
                b["lm"] = teks(m)
                if kosong(kp):
                    b["lk"] = None
            if not kosong(kp):
                b["lk"] = teks(kp)
            if not b["lm"] or not b["lk"]:
                continue
            ms = b["mesin"]
            if (b["mc"] or "").startswith("EM"):
                ms = "EMMA"
            out.append(
                dict(
                    tgl=tgl,
                    mesin=ms,
                    model=b["lm"],
                    komp=b["lk"],
                    qty=angka(h) if b["h"] else None,
                    baris=r,
                    hidden=hidden,
                    qty_ada=bool(b["h"]),
                    teks_h=teks(h) if isinstance(h, str) else "",
                )
            )
    return out


def baca_data(sh: Sheet, mesin: set[str]) -> list[dict]:
    """Gedung D, sheet DATA: satu baris per jam, mesin di kolom MC. Yang diambil hanya `mesin`."""
    idx = {teks(sh.g(1, k)).upper(): k for k in range(1, sh.maxc + 1)}
    out = []
    for r in range(2, sh.maxr + 1):
        mc = teks(sh.g(r, idx["MC"])).upper()
        if mc in mesin:
            m, k = sh.g(r, idx["MODEL"]), sh.g(r, idx["COMPONENT"])
            if kosong(m) or kosong(k):
                continue
            out.append(
                dict(
                    tgl=tanggal(sh.g(r, idx["TANGGAL"])),
                    mesin=mc,
                    model=teks(m),
                    komp=teks(k),
                    qty=angka(sh.g(r, idx["HASIL"])),
                    baris=r,
                    qty_ada=True,
                    hidden=sh.sembunyi or r in sh.baris_h,
                )
            )
    return out


def _tanpa_auto_cutting(sh: Sheet) -> list[dict]:
    """Penanda untuk daily Gedung D yang hari itu tidak memakai OKC atau Laser: tanggalnya ada, hasilnya 0."""
    k = next(k for k in range(1, sh.maxc + 1) if teks(sh.g(1, k)).upper() == "TANGGAL")
    tgl = {d: r for r in range(sh.maxr, 1, -1) if (d := tanggal(sh.g(r, k)))}
    kosongan = dict(mesin="", model="", komp="", qty=0, qty_ada=True, hidden=False)
    return [dict(kosongan, tgl=d, baris=r) for d, r in sorted(tgl.items())]


def baca_daily(wb: Workbook, ged: str) -> list[dict]:
    """Baca semua sheet mesin di daily satu gedung."""
    n = {s.strip().upper(): s for s in wb.sheetnames}
    hasil = []

    def tambah(nama, rows):
        for x in rows:
            x["sheet"] = nama.strip()
            hasil.append(x)

    if ged == "A":
        for s in wb.sheetnames:
            if s.strip().upper().startswith("COM LAS"):
                tambah(s, baca_tabel(Sheet(wb, s), "COMELZ", ("HASIL",)))
    elif ged == "C":
        for k in n:
            if padat(k) == SHEET_C:
                tambah(n[k], baca_tabel(Sheet(wb, n[k]), "COMELZ", ("HASIL",)))
        for k in n:
            if padat(k).startswith("GBOS"):
                tambah(n[k], baca_tabel(Sheet(wb, n[k]), "GBOS", ("HASIL",)))
    elif ged == "D":
        for k in ("COMELZ A", "COMELZ B"):
            if k in n:
                tambah(n[k], baca_tabel(Sheet(wb, n[k]), "COMELZ", ("TOTAL",)))
        if "DATA" in n:
            sh = Sheet(wb, n["DATA"])
            if not hasil:  # tidak memakai COMELZ A/B: Comelz juga dicatat di DATA
                rekap = [wb[n[k]].sheet_state for k in ("COMELZ", "COMELZ A", "COMELZ B") if k in n]
                comelz = baca_data(sh, {"COMELZ"})
                for x in comelz:  # sheet Comelz-nya tersembunyi = tidak jalan
                    x["hidden"] = x["hidden"] or (bool(rekap) and "visible" not in rekap)
                tambah(n["DATA"], comelz)
            tambah(n["DATA"], baca_data(sh, {"LASER"} | set(MESIN_OKC) - {"COMELZ"}))
            if not hasil:
                tambah(n["DATA"], _tanpa_auto_cutting(sh))
    elif ged == "E":
        tambah(n["COMELZ"], baca_tabel(Sheet(wb, n["COMELZ"]), "COMELZ", ("HASIL",)))
        if "LASER" in n:
            tambah(n["LASER"], baca_tabel(Sheet(wb, n["LASER"]), "LASER", ("HASIL",)))
    elif ged == "H":
        tambah(n["COMELZ"], baca_tabel(Sheet(wb, n["COMELZ"]), "COMELZ", ("TOTAL",), mesin_dari=2))
    return hasil
