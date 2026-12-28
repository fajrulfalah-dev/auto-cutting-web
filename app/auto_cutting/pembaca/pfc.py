"""Pembaca PFC (PDF)."""

import collections
import re

from ..nama import teks

JUDUL_MESIN = re.compile(r"CUTT(\.|ING)\s*MACHINE", re.I)  # "Cutt. Machine" atau "Cutting Machine"


def baca_pfc(path: str) -> list[tuple[str, int, str, str]]:
    """Halaman Cutting Die Specification -> [(komponen, pcs, OKC/Laser/Manual, mesin)]"""
    try:
        import pymupdf
    except ImportError:
        import fitz as pymupdf
    hasil = []
    ada_hal = False
    with pymupdf.open(path) as pdf:
        for hal in pdf:
            L = []
            for b in hal.get_text("dict")["blocks"]:
                for l in b.get("lines", []):
                    t = teks("".join(s["text"] for s in l["spans"]))
                    if t:
                        L.append((*l["bbox"], t))
            if not any("CUTTING DIE SPECIFICATION" in x[4].upper() for x in L):
                continue
            kh = next((x for x in L if x[4].upper().startswith("COMPONENT NAME")), None)
            ph = next((x for x in L if x[4].upper().startswith("PIECE")), None)
            if not kh:
                continue
            ada_hal = True
            tengah = lambda x: (x[1] + x[3]) / 2
            batas = ph[0] - 5 if ph else kh[2] + 60
            nomor = [x for x in L if re.fullmatch(r"\d{1,3}", x[4]) and x[2] < kh[0] and x[1] > kh[1]]
            nomor.sort(key=lambda x: x[1])
            baris = []
            for n in nomor:  # tabel atas: nomor, nama, pcs
                if baris and int(n[4]) != baris[-1][0] + 1:
                    break
                nm = sorted(
                    (x for x in L if abs(tengah(x) - tengah(n)) < 5 and n[2] < x[0] < batas),
                    key=lambda x: x[0],
                )
                if not nm:
                    break
                pc = next(
                    (
                        x
                        for x in L
                        if ph
                        and abs(tengah(x) - tengah(n)) < 5
                        and ph[0] - 15 < x[0] < ph[2] + 15
                        and re.fullmatch(r"\d+", x[4])
                    ),
                    None,
                )
                baris.append((int(n[4]), " ".join(x[4] for x in nm), int(pc[4]) if pc else 2, n[3]))
            if not baris:
                continue
            bawah = max(b[3] for b in baris)
            kotak = []
            for no, nm, _, _ in baris:  # kotak gambar tiap komponen
                c = [
                    x
                    for x in L
                    if x[4] == str(no)
                    and x[1] > bawah
                    and any(
                        y[4].upper() == nm.upper() and abs(tengah(y) - tengah(x)) < 6 and y[0] > x[0]
                        for y in L
                    )
                ]
                if c:
                    kotak.append((no, c[0][0], c[0][1]))
            mesin = collections.defaultdict(list)
            jangkar = [x for x in L if JUDUL_MESIN.match(x[4])]
            for j in jangkar:
                k = [q for q in kotak if q[1] <= j[0] and q[2] < j[1]]
                if not k:
                    continue
                y = max(q[2] for q in k)
                k = [q for q in k if abs(q[2] - y) < 15]
                no = max(k, key=lambda q: q[1])[0]
                for x in sorted(L, key=lambda x: x[1]):
                    if (
                        j[0] - 20 < x[0] < j[0] + 30
                        and j[3] - 2 < x[1] < j[3] + 55
                        and re.search("[A-Za-z]{3}", x[4])
                    ):
                        mesin[no].append(x[4])
            for no, nm, pc, _ in baris:
                m = " ".join(mesin[no]).upper()
                d = (
                    "OKC"
                    if re.search(r"COMELZ|\bEMM?A\b|GBOS|WIN\s*-?G?\s*-?WING|WING.?WING", m)
                    else "Laser" if "LASER" in m else "Manual"
                )
                hasil.append((nm, pc, d, ", ".join(mesin[no])))
    if not ada_hal:
        raise ValueError(
            "Halaman Cutting Die Specification tidak ditemukan, atau PDF-nya hasil scan (teksnya tidak bisa dibaca)."
        )
    if not hasil:
        raise ValueError("Halaman Cutting Die Specification ada, tetapi daftar komponennya tidak terbaca.")
    return hasil
