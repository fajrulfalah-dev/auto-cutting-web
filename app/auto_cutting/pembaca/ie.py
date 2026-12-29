"""Pembaca file IE (Line Balancing Sheet): mesin tiap komponen menurut IE."""

import re
from typing import BinaryIO

import openpyxl
from openpyxl import Workbook

from ..nama import teks
from .lembar import Sheet
from .pfc import mesin_ke_tanda

JUDUL_MESIN = re.compile(r"(NAMA |JENIS |TYPE )?(MACHINE|MESIN)\b.*|M/?C", re.I)
JUDUL_KOMPONEN = re.compile(r"(NAMA |NAME OF )?(COMPONENT|KOMPONEN|PART NAME)\b.*", re.I)
JUDUL_MODEL = re.compile(r"(NAMA )?MODEL( NAME)?\s*:?", re.I)
JUDUL_ARTIKEL = re.compile(r"ARTICLE( NAME| NO)?\.?\s*:?", re.I)
AKHIR = re.compile(r"(GRAND )?TOTAL\b|SUMMARY\b|MAN POWER", re.I)
# proses sesudah atau di luar pemotongan komponen, jadi tidak menentukan mesin potong
BUKAN_POTONG = re.compile(
    r"SKIV|MANUAL|ZIG|FLAT|FOLD|\bHM\b|LAMINAT|PUNCH|PRESS|STITCH|POST\b|HAMMER|TRIM|NEEDLE",
    re.I,
)

MESIN_POTONG = re.compile(r"CUT|BEAM|SWING|ATOM|LASER|COMELZ|EMMA|GBOS|WINWING", re.I)  # misalnya Beam Press


def _nilai_label(sh: Sheet, pola: re.Pattern, batas: int) -> str:
    """Isi di sebelah kanan label (misalnya Model) yang ada di atas tabel."""
    for (r, k), v in sorted(sh.c.items()):
        if r >= batas or not isinstance(v, str):
            continue
        t = teks(v)
        if pola.fullmatch(t):
            isi = (teks(sh.g(r, j)).lstrip(": ") for j in range(k + 1, k + 8))
            return next((x for x in isi if x), "")
        if ":" in t and pola.fullmatch(t.split(":", 1)[0].strip()):
            return t.split(":", 1)[1].strip()
    return ""


def _header(sh: Sheet) -> tuple[int, int, int] | None:
    """(baris, kolom mesin, kolom komponen). Judulnya bisa selisih satu baris karena sel digabung."""
    mesin = [rk for rk, v in sorted(sh.c.items()) if JUDUL_MESIN.fullmatch(teks(v))]
    komp = [rk for rk, v in sorted(sh.c.items()) if JUDUL_KOMPONEN.fullmatch(teks(v))]
    for r, k in komp:
        dekat = [(abs(k - km), km) for rm, km in mesin if abs(rm - r) <= 1]
        if dekat:
            return r, min(dekat)[1], k
    return None


def _baca_sheet(sh: Sheet) -> dict | None:
    """Satu susunan mesin: {model, artikel, baris: [{nama, mesin, tanda}], lewati: [nama proses]}"""
    h = _header(sh)
    if h is None:
        return None
    r0, km, kk = h
    mesin, baris, lewati = "", [], []
    for r in range(r0 + 1, sh.maxr + 1):
        m, k = teks(sh.g(r, km)), teks(sh.g(r, kk))
        if AKHIR.match(m) or AKHIR.match(k):
            break
        if re.search("[A-Za-z]{2}", m) and not JUDUL_MESIN.fullmatch(m):
            mesin = m  # sel mesin digabung: berlaku sampai mesin berikutnya
        if r in sh.baris_h or not re.search("[A-Za-z]{2}", k) or k.startswith("#") or not mesin:
            continue
        if BUKAN_POTONG.search(mesin) and not MESIN_POTONG.search(mesin):
            lewati.append(f"{k} ({mesin})")
        else:
            baris.append(dict(nama=k, mesin=mesin, tanda=mesin_ke_tanda([mesin])))
    if not baris:
        return None
    model, artikel = (_nilai_label(sh, p, r0) for p in (JUDUL_MODEL, JUDUL_ARTIKEL))
    return dict(sheet=sh.nama.strip(), model=model, artikel=artikel, baris=baris, lewati=lewati)


def cari_ie(wb: Workbook) -> list[dict]:
    """Semua susunan mesin di file IE, satu per sheet yang terlihat. Kosong kalau bukan file IE."""
    hasil = []
    for nama in wb.sheetnames:
        if getattr(wb[nama], "sheet_state", "") != "visible" or not hasattr(wb[nama], "iter_rows"):
            continue
        x = _baca_sheet(Sheet(wb, nama))
        if x:
            hasil.append(x)
    return [x for x in hasil if x["model"]] or hasil  # sheet tanpa nama model biasanya hanya bank data


def baca_ie(path: str | BinaryIO) -> list[dict]:
    """Baca file IE. Hasil: daftar susunan mesin, misalnya artikel reguler dan leather."""
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        hasil = cari_ie(wb)
        if not hasil:
            raise ValueError(
                "Tabel IE tidak ditemukan. File harus punya sheet dengan judul kolom MACHINE dan COMPONENT. "
                f"Sheet di file ini: {', '.join(s.strip() for s in wb.sheetnames[:15])}."
            )
        return hasil
    finally:
        wb.close()
