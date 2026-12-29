"""Normalisasi dan pencocokan nama model serta komponen."""

import difflib
import functools
import re
from collections.abc import Callable, Iterable


def teks(v: object) -> str:
    """Ubah nilai sel menjadi teks satu baris tanpa spasi berlebih."""
    return re.sub(r"\s+", " ", str(v)).strip() if v is not None else ""


def padat(s: str) -> str:
    """Sisakan huruf besar dan angka saja, untuk membandingkan nama."""
    return re.sub(r"[^A-Z0-9]", "", s.upper())


def angka(v: object) -> float:
    """Nilai sel sebagai angka; selain angka dianggap 0."""
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0.0


def kosong(v: object) -> bool:
    """True untuk sel kosong, tanda '-', atau kesalahan Excel seperti #N/A."""
    return v is None or teks(v) in ("", "-") or teks(v).startswith("#")


@functools.lru_cache(maxsize=20000)
def urai_model(nama: str) -> tuple[str, frozenset[str], frozenset[str]]:
    """-> (nama dasar, {gender}, {lebar}). Contoh: RUNFALCON 6 M/W/WIDE.

    Hasilnya diingat, karena nama yang sama muncul ribuan kali di daily sebulan.
    """
    s = teks(nama).upper()
    s = re.sub(r"(\d)\.0\b", r"\1", s)
    s = re.sub(r"^GC\b", "GRAND COURT", s)
    s = re.sub(r"\b(UNX|UN|UNISEX)\b", "U", s)
    s = re.sub(r"\b(INFANT|INF)\b", "I", s)
    s = re.sub(r"\bMW\b", "M/W", s)
    s = re.sub(r"(\d)([MWU])$", r"\1 \2", s)
    if re.search(r"/\s*WIDE\b", s):  # M/W/WIDE = reguler + wide + extra wide
        lebar = {"REG", "WIDE", "XWIDE"}
        s = re.sub(r"/\s*WIDE\b", " ", s)
    elif "EXTRA WIDE" in s:
        lebar = {"XWIDE"}
        s = s.replace("EXTRA WIDE", " ")
    elif re.search(r"\bWIDE\b", s):
        lebar = {"WIDE"}
        s = re.sub(r"\bWIDE\b", " ", s)
    else:
        lebar = {"REG"}
    s = teks(s)
    m = re.search(r"\s([MWUKJCI](?:/[MWUKJCI])*)$", s)
    gender = set(m[1].split("/")) if m else set()
    return padat(s[: m.start()] if m else s), frozenset(gender), frozenset(lebar)


def cocok_model(nama: str, daftar: Iterable[str]) -> list[str]:
    """Cari semua model di daftar yang dimaksud oleh nama."""
    b, g, l = urai_model(nama)
    return [
        x for x in daftar for (b2, g2, l2) in [urai_model(x)] if b == b2 and l2 <= l and (not g or g & g2)
    ]


@functools.lru_cache(maxsize=20000)
def urai_komp(nama: str) -> tuple[str, frozenset[str], int]:
    """-> (nama dasar, {sisi}, potongan ke-). Hasilnya diingat, seperti urai_model."""
    s = " " + teks(nama).upper() + " "
    s = re.sub(r"\bRF\b", "REINF", s)
    s = re.sub(r"\bOLAY\b", "OVERLAY", s)
    s = re.sub(r"\bULAY\b", "UNDERLAY", s)
    s = re.sub(r"\bSTRIPE\b", "STRIPES", s)
    cut = 0
    if re.search(r"RE[- ]?CUT|\b(2ND|SECOND)\b", s):
        cut = 2
    elif re.search(r"\b(1ST|FIRST)\b", s):
        cut = 1
    s = re.sub(r"\bRE[- ]?CUT(T?ING|T)?\b|\b(1ST|2ND|FIRST|SECOND)\b(\s*(CUTT?|C/?D)\b)?", " ", s)
    sisi = set()
    if re.search(r"\bL/M\b|\bLM\b", s):
        sisi = {"L", "M"}
        s = re.sub(r"\bL/M\b|\bLM\b", " ", s)
    if re.search(r"\bLAT(ERAL)?\b", s):
        sisi.add("L")
    if re.search(r"\bMED(IAL)?\b", s):
        sisi.add("M")
    s = re.sub(r"\bLAT(ERAL)?\b|\bMED(IAL)?\b", " ", s)
    return padat(s), frozenset(sisi or {"L", "M"}), cut


def cocok_komp(nama: str, daftar: list[str]) -> list[int]:
    """Indeks komponen di daftar yang dimaksud oleh nama di daily."""
    b, sisi, cut = urai_komp(nama)
    c = [(i, urai_komp(x)) for i, x in enumerate(daftar)]
    c = [(i, p) for i, p in c if p[0] == b and p[1] & sisi]
    if cut:  # daily menyebut potongan tertentu
        return [i for i, p in c if p[2] == cut] or [i for i, p in c if p[2] == 0]
    polos = [i for i, p in c if p[2] == 0]  # ada baris biasa -> jangan ikutkan Recutt
    if polos:
        return polos
    return (
        [i for i, p in c] if any(p[2] == 1 for i, p in c) else []
    )  # First + Re Cut -> keduanya; hanya Recutt -> tanya


def sama_model(nama: str, daftar: Iterable[str]) -> str | None:
    """Model yang persis sama (dasar, gender, lebar) walau penulisannya berbeda."""
    p = urai_model(nama)
    return next((x for x in daftar if padat(x) == padat(nama)), None) or next(
        (x for x in daftar if urai_model(x) == p), None
    )


def kunci_abjad(nama: str) -> list[tuple]:
    """Kunci urutan abjad nama model. Spasi dan tanda baca diabaikan (GRANDCOURT = GRAND COURT).

    Angka diurutkan sebagai angka, jadi 6.0 sama dengan 6, dan angka mendahului huruf.
    """
    bagian = re.findall(
        r"(\d+(?:\.\d+)?)|([^\W\d_]+)", re.sub(r"(?<!\d)[\s.]+(?!\d)", "", teks(nama).upper())
    )
    return [(0, float(n), "") if n else (1, 0.0, h) for n, h in bagian]


def posisi_abjad(nama: str, daftar: list[str | None]) -> int:
    """Tempat menyisipkan nama di daftar yang kira-kira urut abjad. None di daftar tidak dihitung.

    Report asli tidak selalu urut, jadi dipilih tempat yang paling sedikit menyalahi abjad.
    """
    k = kunci_abjad(nama)
    lebih = [None if x is None else kunci_abjad(x) > k for x in daftar]
    salah = sum(x is False for x in lebih)  # di paling atas: semua yang lebih kecil ada di bawahnya
    terbaik, posisi = salah, 0
    for i, x in enumerate(lebih, 1):
        salah += (x is True) - (x is False)
        if salah < terbaik:
            terbaik, posisi = salah, i
    return posisi


def saran(nama: str, daftar: list[str], urai: Callable[[str], tuple]) -> str:
    """Usulkan padanan yang namanya paling mirip, dipisah '; '. Kosong kalau tidak ada yang cukup mirip."""
    k = urai(nama)[0]
    best = (0, "")
    if urai is urai_model:  # utamakan gender & lebar yang sama
        _, g, l = urai(nama)
        for syarat in (
            lambda p: (not g or not p[1] or p[1] & g) and p[2] <= l,
            lambda p: not g or not p[1] or p[1] & g,
        ):
            d = [x for x in daftar if syarat(urai(x))]
            if d:
                daftar = d
                break
    elif not urai(nama)[2]:
        daftar = [x for x in daftar if urai(x)[2] != 2] or daftar  # jangan sarankan Recutt
    for x in daftar:
        k2 = urai(x)[0]
        r = difflib.SequenceMatcher(None, k, k2).ratio()
        if sorted(k) == sorted(k2):
            r = 1
        elif urai is urai_komp and min(len(k), len(k2)) >= 4 and (k.startswith(k2) or k2.startswith(k)):
            r = max(r, 0.8)
        if r > best[0]:
            best = (r, x)
    if best[0] < (0.75 if urai is urai_model else 0.6):
        return ""
    k2 = urai(best[1])[0]
    return "; ".join(x for x in daftar if urai(x)[0] == k2)


def kunci_m(j: str, m: str) -> str:
    """Bagian model dari kunci kamus. Untuk komponen: NAMA/GENDER/LEBAR, karena tiap versi punya daftar sendiri."""
    if m == "*":
        return "*"
    if j != "KOMPONEN":
        return padat(m)
    dasar, gender, lebar = urai_model(m)
    return "/".join((dasar, "".join(sorted(gender)), "+".join(sorted(lebar))))


def kunci_keluarga(k: tuple[str, str, str]) -> tuple[str, str, str]:
    """Kunci komponen tanpa gender dan lebar, sama untuk semua versi satu model."""
    return (k[0], k[1].split("/")[0], k[2])


def kunci_n(j: str, n: str) -> str:
    """Bagian nama dari kunci kamus."""
    if j == "KOMPONEN":
        b, s, c = urai_komp(n)
        return f'{b}|{"".join(sorted(s))}|{c}'
    return padat(re.sub(r"(\d)\.0\b", r"\1", teks(n).upper()))


def kunci(j: str, m: str, n: str) -> tuple[str, str, str]:
    """Kunci kamus padanan: (jenis, model, nama) yang sudah dinormalkan."""
    return (j, kunci_m(j, m), kunci_n(j, n))


def sheet_data_cutting(sheet: Iterable[str]) -> str | None:
    """Nama asli sheet Data Cutting di report bulanan, atau None.

    Akhiran seperti "Data Cutting-UP" diterima kalau ada sheet Summary atau ALL Monthly,
    supaya file lain yang kebetulan punya sheet mirip tidak dianggap report.
    """
    daftar = {teks(s).upper(): s for s in sheet}
    if "DATA CUTTING" in daftar:
        return daftar["DATA CUTTING"]
    if "SUMMARY" in daftar or "ALL MONTHLY" in daftar:
        return next((s for n, s in daftar.items() if n.startswith("DATA CUTTING")), None)
    return None
