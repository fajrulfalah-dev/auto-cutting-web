"""Pembaca PFC (PDF)."""

import collections
import re

from ..nama import teks
from .pfc_kotak import baca_kotak, label_terselip, mesin_di_bawah

JUDUL_MESIN = re.compile(r"CUT[A-Z]*\s*\.?\s*MACHINE", re.I)  # Cutt. Machine, Cutt Machine, Cutting Machine
LAPIS = re.compile(r"\s+\d+(\s*/\s*\d+)?(\s*M)?$", re.I)  # isi kolom Max. Layer yang ikut terbaca: "4/5 M"


def _singkatan(a: str, b: str) -> bool:
    """Nama yang sama dengan kata disingkat: "3 Stripes Lat/Med" dan "3 Stripes Lateral/Medial"."""
    ka, kb = (re.findall(r"[A-Z0-9]+", s.upper()) for s in (a, b))
    return len(ka) == len(kb) and all(x.startswith(y) or y.startswith(x) for x, y in zip(ka, kb))


def _judul_gabung(L: list[tuple], baris: list[tuple], bawah: float) -> list[tuple[int, float, float]]:
    """Judul kotak yang nomor dan namanya menyatu, misalnya "12-Collar Lining" -> [(nomor, x, y)]"""
    polos = lambda s: re.sub(r"[^A-Z0-9]", "", s.upper())
    asli = {no: nm for no, nm, _, _ in baris}
    nama = {no: polos(nm) for no, nm in asli.items()}
    persis, mirip = {}, {}
    for x in L:
        m = re.match(r"(\d{1,3})(?!\d)\s*([-\u2010-\u2015.]?)\s*(.+)", x[4])
        if not m or x[1] <= bawah or int(m[1]) not in nama:
            continue
        no, judul = int(m[1]), polos(m[3])
        if judul == nama[no]:
            persis.setdefault(no, (no, x[0], x[1]))
        elif (
            m[2]
            and len(judul) > 3
            and (judul.startswith(nama[no]) or nama[no].startswith(judul) or _singkatan(m[3], asli[no]))
        ):
            mirip.setdefault(no, (no, x[0], x[1]))  # nama di kotak lebih pendek atau lebih panjang
    return list({**mirip, **persis}.values())


def _pasangkan(jangkar: list[tuple], judul: list[tuple[int, float, float]], semua: set[int]) -> dict:
    """Nomor kotak untuk tiap tulisan Cutting Machine -> {urutan di jangkar: nomor}

    Satu judul hanya untuk satu tabel. Tabel yang judulnya tidak terbaca memakai nomor yang
    terlewat di sebelahnya, bukan nomor kotak tetangganya.
    """
    hasil, sisa = {}, []
    for i, j in enumerate(jangkar):
        if i in hasil or i in sisa:
            continue
        teman = [
            n for n, x in enumerate(jangkar) if abs(x[1] - j[1]) < 15 and n not in hasil and n not in sisa
        ]
        teman.sort(key=lambda n: jangkar[n][0])
        atas = [q for q in judul if q[2] < j[1] and q[0] not in hasil.values()]
        y = max((q[2] for q in atas), default=0)
        sebaris = sorted((q for q in atas if abs(q[2] - y) < 15), key=lambda q: q[1])
        if len(teman) == len(sebaris):  # judul bisa rata kiri atau di tengah kotak, jadi pakai urutannya
            hasil.update({n: q[0] for n, q in zip(teman, sebaris)})
            continue
        jarak = sorted((abs(q[1] - jangkar[n][0]), n, q[0]) for n in teman for q in sebaris)
        for _, n, no in jarak:
            if n not in hasil and no not in hasil.values():
                hasil[n] = no
        sisa += [n for n in teman if n not in hasil]
    for n in sisa:
        x, y = jangkar[n][:2]
        tetangga = [(jangkar[k][0], no) for k, no in hasil.items() if abs(jangkar[k][1] - y) < 15]
        kiri = max((t for t in tetangga if t[0] < x), default=None)
        kanan = min((t for t in tetangga if t[0] > x), default=None)
        calon = [kiri[1] + 1] if kiri else []
        calon += [kanan[1] - 1] if kanan else []
        no = next((c for c in calon if c in semua and c not in hasil.values()), None)
        if no is not None:
            hasil[n] = no
    return hasil


def _dev(mesin: list[str]) -> str:
    """Prioritas mesin: OKC, lalu Laser, sisanya Manual."""
    m = " ".join(mesin).upper()
    if re.search(r"COMELZ|\bEMM?A\b|GBOS|WIN\s*-?G?\s*-?WING|WING.?WING", m):
        return "OKC"
    return "Laser" if "LASER" in m else "Manual"


def baca_pfc(path: str) -> list[tuple[str, int, str, str]]:
    """Halaman Cutting Die Specification -> [(komponen, pcs, OKC/Laser/Manual, mesin)]"""
    try:
        import pymupdf
    except ImportError:
        import fitz as pymupdf
    hasil = []
    ada_hal = False
    sudah = set()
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
            ada_hal = True
            kh = next((x for x in L if x[4].upper().startswith("COMPONENT NAME")), None)
            ph = next((x for x in L if x[4].upper().startswith("PIECE")), None)
            kotak = [] if kh else baca_kotak(hal)
            for no, nm, pc, ms in kotak:  # tanpa tabel daftar: tiap komponen punya kotak sendiri
                if (no, nm) not in sudah:
                    sudah.add((no, nm))
                    hasil.append((nm, pc, _dev(ms), ", ".join(ms)))
            if not kh:
                continue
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
            gabung = [] if kotak else _judul_gabung(L, baris, bawah)
            mesin = collections.defaultdict(list)
            jangkar = [x for x in L if JUDUL_MESIN.match(x[4])]
            if gabung and not hal.rotation:
                jangkar += label_terselip(hal, jangkar)
            pasangan = _pasangkan(jangkar, gabung, {b[0] for b in baris}) if gabung else {}
            for i, j in enumerate(jangkar):
                kanan, dasar = j[0] + 30, j[3] + 55
                if gabung:
                    no = pasangan.get(i)
                    # huruf dan jarak barisnya bisa lebih besar, asal tidak masuk ke kotak di bawahnya
                    kanan = j[0] + 45
                    dasar = min([j[3] + 90, *(q[2] - 2 for q in gabung if q[2] > j[3])])
                else:
                    k = [q for q in kotak if q[1] <= j[0] and q[2] < j[1]]
                    y = max((q[2] for q in k), default=0)
                    k = [q for q in k if abs(q[2] - y) < 15]
                    no = max(k, key=lambda q: q[1])[0] if k else None
                if no is None:
                    continue
                for x in sorted(L, key=lambda x: x[1]):
                    if (
                        j[0] - 20 < x[0] < kanan
                        and j[3] - 2 < x[1] < dasar
                        and re.search("[A-Za-z]{3}", x[4])
                        and not re.match("MATERIAL PER|.*CONFIDENTIAL", x[4], re.I)
                    ):
                        mesin[no].append(LAPIS.sub("", x[4]) if gabung else x[4])
                if gabung and not mesin[no] and not hal.rotation:
                    mesin[no] = mesin_di_bawah(hal, j, jangkar)
            for no, nm, pc, _ in baris:
                hasil.append((nm, pc, _dev(mesin[no]), ", ".join(mesin[no])))
    if not ada_hal:
        raise ValueError(
            "Halaman Cutting Die Specification tidak ditemukan, atau PDF-nya hasil scan (teksnya tidak bisa dibaca)."
        )
    if not hasil:
        raise ValueError("Halaman Cutting Die Specification ada, tetapi daftar komponennya tidak terbaca.")
    return hasil
