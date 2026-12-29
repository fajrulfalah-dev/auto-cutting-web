"""Projection: cocokkan nama komponen di file IE atau PFC dengan daftar komponen model, lalu pasang tandanya."""

import re
from collections.abc import Iterator

from ..nama import kunci, kunci_keluarga, padat, sama_model, saran, urai_komp

URUTAN = ("OKC", "Laser", "Manual")  # kalau satu komponen tertulis di beberapa mesin


def rapikan_nama(nama: str) -> str:
    """Samakan ejaan yang sering berbeda antara IE dan PFC."""
    s = nama.upper().replace("’", "'")
    s = re.sub(r"\bO'\s*LAY\b", "OLAY", s)
    s = re.sub(r"\bU'\s*LAY\b", "ULAY", s)
    s = re.sub(r"\bTOUNGE\b", "TONGUE", s)
    return re.sub(r"^\s*CUTTING\s+(?!SET\b|EYESTAY ACCENT)", "", s)


def _bagian(nama: str) -> list[tuple]:
    """Komponen yang dimaksud satu nama di IE. "Toe Cap & Collar Olay (1st Cut)" berarti dua komponen."""
    s = rapikan_nama(nama)
    utuh = urai_komp(s)
    hasil = [utuh]
    isi = re.search(r"\bSET\s*\((.*?)\)?$", s)
    s = isi[1] if isi else s
    if isi or "&" in s or "," in s or "+" in s:
        for t in re.split(r"[&,+]", s):
            dasar, sisi, cut = urai_komp(t)
            if dasar and not dasar.isdigit():
                hasil.append((dasar, sisi, cut or utuh[2]))
    return hasil


def _cocok(komp: tuple, ie: list[tuple]) -> bool:
    """True kalau nama IE jelas memuat komponen ini. Potongan kedua (Recutt) tidak disamakan dengan yang lain."""
    dasar, sisi, cut = komp
    return any(b == dasar and s & sisi and (c == cut or {c, cut} == {0, 1}) for b, s, c in ie)


def _kunci_nama(nama: str) -> str:
    return kunci("KOMPONEN", "*", rapikan_nama(nama))[2]


def bandingkan_ie(blok: str, daftar: list[str], baris: list[dict], simpanan: dict[str, dict]) -> list[dict]:
    """Untuk tiap komponen model: nama mana di file IE yang dimaksud.

    Hasil per komponen: {nama, ie: [indeks baris], status}. Status: ingat (pernah dijawab), sama,
    mirip (perlu dicek pengguna), atau kosong (tidak ditemukan).
    simpanan: IE yang pernah disimpan, untuk mengingat pasangan nama.
    """
    nama_ie = [_kunci_nama(b["nama"]) for b in baris]
    bagian = [_bagian(b["nama"]) for b in baris]
    urut = lambda ix: sorted(ix, key=lambda i: URUTAN.index(baris[i]["tanda"]))
    keluarga = kunci_keluarga(kunci("KOMPONEN", blok, ""))[1]

    def ingatan(sendiri: bool) -> dict[str, set[str]]:
        hasil = {}
        for m, isi in simpanan.items():
            if (kunci_keluarga(kunci("KOMPONEN", m, ""))[1] == keluarga) == sendiri:
                for komp, (_, ie) in isi["komp"].items():
                    if ie:
                        hasil.setdefault(_kunci_nama(komp), set()).add(_kunci_nama(ie))
        return hasil

    sendiri, lain = ingatan(True), ingatan(False)
    hasil = []
    for nama in daftar:
        k = _kunci_nama(nama)
        pernah = lambda d: urut(i for i, n in enumerate(nama_ie) if n in d.get(k, ()))
        ix, status = pernah(sendiri), "ingat"
        if not ix:
            urai = urai_komp(rapikan_nama(nama))
            ix, status = urut(i for i, p in enumerate(bagian) if _cocok(urai, p)), "sama"
            persis = [i for i in ix if any(p[2] == urai[2] and p[0] == urai[0] for p in bagian[i])]
            ix = persis or ix
            if len({baris[i]["tanda"] for i in ix}) > 1:
                status = "mirip"  # tertulis di beberapa mesin, biar pengguna yang memastikan
        if not ix:
            ix, status = pernah(lain), "ingat"
        if not ix:
            s = saran(rapikan_nama(nama), [rapikan_nama(b["nama"]) for b in baris], urai_komp).split("; ")[0]
            ix = [i for i, b in enumerate(baris) if s and rapikan_nama(b["nama"]) == s][:1]
            status = "mirip" if ix else ""
        hasil.append(dict(nama=nama, ie=ix, status=status))
    return hasil


def pasang_ie(rep, simpanan: dict[str, dict]) -> None:
    """Pasang IE yang disimpan pengguna ke blok report. Komponen yang tidak disebut tidak berubah."""
    for blok, i, tanda in _isian(rep, simpanan):
        rep.isi_ie(blok, i, tanda)


def pasang_dev(rep, simpanan: dict[str, dict]) -> None:
    """Pasang Dev yang disimpan pengguna, hanya di komponen yang Dev-nya masih kosong."""
    for blok, i, tanda in _isian(rep, simpanan):
        if not rep.blok[blok]["komp"][i]["dev"]:
            rep.isi_dev(blok, i, tanda)


def _isian(rep, simpanan: dict[str, dict]) -> Iterator[tuple[str, int, str]]:
    """(blok, nomor komponen, tanda) untuk tiap komponen yang disebut di simpanan."""
    for model, isi in simpanan.items():
        blok = sama_model(model, rep.blok)
        if not blok:
            continue
        tanda = {padat(k): t for k, (t, _) in isi["komp"].items()}
        for i, c in enumerate(rep.blok[blok]["komp"]):
            if padat(c["nama"]) in tanda:
                yield blok, i, tanda[padat(c["nama"])]
