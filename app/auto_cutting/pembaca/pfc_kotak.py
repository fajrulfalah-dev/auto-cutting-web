"""Pembaca PFC tanpa tabel daftar: tiap komponen punya kotak sendiri dengan nomor, nama, dan pcs."""

import re

BATAS_TABEL = re.compile(r"MATERIAL|CUTT|COMPONENT|PIECE|OSC\b|PAGE\b")  # baris yang bukan nama mesin
TINGGI_TABEL = 110


def _kata(hal) -> list[tuple]:
    """Semua kata di halaman: (x0, y0, x1, y1, teks), mengikuti arah halaman yang diputar."""
    putar = hal.rotation_matrix
    hasil = []
    for w in hal.get_text("words"):
        a, b = w[0] * putar.a + w[1] * putar.c + putar.e, w[0] * putar.b + w[1] * putar.d + putar.f
        c, d = w[2] * putar.a + w[3] * putar.c + putar.e, w[2] * putar.b + w[3] * putar.d + putar.f
        hasil.append((min(a, c), min(b, d), max(a, c), max(b, d), w[4]))
    return hasil


def _cy(w: tuple) -> float:
    return (w[1] + w[3]) / 2


def _label(W: list[tuple], awal: str, lanjutan: str) -> list[tuple]:
    """Label dua kata yang bersebelahan atau bertumpuk, misalnya COMPONENT NAME -> [(x0, y0, x1, y1)]"""
    hasil = []
    for a in (w for w in W if re.fullmatch(awal, w[4].upper())):
        t = a[3] - a[1]
        for b in W:
            if not re.match(lanjutan, b[4].upper()):
                continue
            sebelah = abs(_cy(b) - _cy(a)) < t / 2 and -1 < b[0] - a[2] < 2 * t
            bawah = 0 < _cy(b) - _cy(a) < 2.5 * t and b[0] < a[2] and b[2] > a[0]
            if sebelah or bawah:
                hasil.append((min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])))
                break
    return hasil


def _baris(W: list[tuple]) -> list[str]:
    """Gabungkan kata yang sejajar menjadi baris teks, dari atas ke bawah."""
    grup = []
    for w in sorted(W, key=_cy):
        if grup and abs(_cy(w) - _cy(grup[-1][0])) < (w[3] - w[1]) / 2:
            grup[-1].append(w)
        else:
            grup.append([w])
    return [" ".join(w[4] for w in sorted(g)) for g in grup]


def _kepala(W: list[tuple], c: tuple, piece: list[tuple], kanan: float) -> tuple[int, str, int] | None:
    """Nomor, nama, dan pcs di sebelah kanan label COMPONENT NAME."""
    p = min(
        (p for p in piece if c[2] < p[0] < kanan and p[1] < c[3] and p[3] > c[1]),
        key=lambda p: p[0],
        default=None,
    )
    if p is None:
        return None
    pita = [w for w in W if c[1] - 3 < _cy(w) < c[3] + 3]
    isi = sorted(w for w in pita if w[0] >= c[2] - 1 and w[2] <= p[0] + 1)
    if len(isi) < 2 or not re.fullmatch(r"\d{1,3}", isi[0][4]):
        return None
    pcs = [w for w in pita if p[2] - 1 <= w[0] < min(kanan, p[2] + 100) and re.fullmatch(r"\d{1,2}", w[4])]
    return int(isi[0][4]), " ".join(_baris(isi[1:])), int(min(pcs)[4]) if pcs else 2


def _mesin(W: list[tuple], j: tuple, kiri: float, kanan: float) -> list[str]:
    """Nama mesin di bawah tulisan CUTT. MACHINE, tanpa kolom MAX. LAYER."""
    maks = [
        w[0]
        for w in W
        if w[4].upper().startswith("MAX") and j[2] - 1 < w[0] < kanan and j[1] - 8 < _cy(w) < j[3] + 8
    ]
    tepi = min(maks, default=min(kanan, j[2] + 40))
    kolom = [
        w
        for w in W
        if max(kiri, j[0] - 45) <= w[0]
        and (w[0] + w[2]) / 2 < tepi
        and j[3] - 1 < _cy(w) < j[3] + TINGGI_TABEL
    ]
    hasil = []
    for t in _baris(kolom):
        if BATAS_TABEL.match(t.upper()) or "CONFIDENTIAL" in t.upper():
            break
        t = re.sub(r"\s+\d+(\s*/\s*\d+)?(\s*M)?$", "", t, flags=re.I)
        if re.search("[A-Za-z]{3}", t):
            hasil.append(t)
    return hasil


def label_terselip(hal, dikenal: list[tuple]) -> list[tuple]:
    """Label Cutt Machine yang tidak berdiri sendiri: menempel ke tulisan lain, terpecah, atau salah ketik.

    `dikenal` = label yang sudah ditemukan. Kata "machine" di catatan biasa tidak dihitung.
    """
    W = _kata(hal)
    calon = _label(W, r"CUT[A-Z]*\.?", r"M[AE]CHIN")
    for w in W:
        maks = any(
            x[4].upper().startswith("MAX") and 0 < x[0] - w[2] < 120 and abs(_cy(x) - _cy(w)) < 10 for x in W
        )
        if maks and re.match(r"M[AE]CHIN", w[4].upper()):
            calon.append(w[:4])
    hasil = []
    for c in calon:
        bertumpuk = (c[0] < j[2] and c[2] > j[0] and c[1] < j[3] and c[3] > j[1] for j in [*dikenal, *hasil])
        if not any(bertumpuk):
            hasil.append((*c, "CUTT MACHINE"))
    return hasil


def mesin_di_bawah(hal, j: tuple, jangkar: list[tuple]) -> list[str]:
    """Nama mesin di bawah satu label, dengan jangkauan lebih lebar ke kiri dan kanan."""
    sebaris = [x for x in jangkar if abs(_cy(x) - _cy(j)) < 15]
    kanan = min((x[0] for x in sebaris if x[0] > j[2]), default=float("inf"))
    kiri = max((x[2] for x in sebaris if x[2] < j[0]), default=0)
    return _mesin(_kata(hal), j, kiri, kanan)


def baca_kotak(hal) -> list[tuple[int, str, int, list[str]]]:
    """Semua kotak komponen di satu halaman -> [(nomor, nama, pcs, [mesin])], urut nomor."""
    W = _kata(hal)
    komponen = _label(W, "COMPONENT", r"NAME\b")
    piece = _label(W, "PIECES?", r"/?\s*PCS")
    mesin = _label(W, r"CUT[A-Z]*\.?", r"MACHINE")
    if not komponen or not mesin:
        return []
    # biasanya nama di atas dan tabel mesin di bawahnya; kalau tabel mesin yang paling atas, sebaliknya
    turun = min(c[1] for c in komponen) < min(j[1] for j in mesin)
    hasil = []
    for c in komponen:
        kanan = min((k[0] for k in komponen if k[0] > c[2]), default=float("inf"))
        kepala = _kepala(W, c, piece, kanan)
        if kepala is None:
            continue
        kiri = c[0] - 5
        sekolom = [k for k in komponen if abs(k[0] - c[0]) < 30]
        if turun:
            batas = min((k[1] for k in sekolom if k[1] > c[3]), default=float("inf"))
            calon = [j for j in mesin if kiri <= j[0] < kanan and c[3] <= j[1] < batas]
        else:
            batas = max((k[3] for k in sekolom if k[3] < c[1]), default=0)
            calon = [j for j in mesin if kiri <= j[0] < kanan and batas <= j[1] < c[1]]
        nama = [m for j in sorted(calon, key=lambda j: j[1]) for m in _mesin(W, j, kiri, kanan)]
        hasil.append((*kepala, nama))
    return sorted(hasil, key=lambda h: h[0])
