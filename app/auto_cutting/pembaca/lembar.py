"""Isi satu sheet Excel input beserta status tersembunyinya."""

import datetime as dt
import re

from ..nama import teks

BULAN_ID = dict(
    januari=1,
    februari=2,
    maret=3,
    april=4,
    mei=5,
    juni=6,
    juli=7,
    agustus=8,
    september=9,
    oktober=10,
    november=11,
    desember=12,
)


def tanggal(v: object) -> dt.date | None:
    """Baca tanggal dari sel tanggal atau teks seperti '3 Oktober 2026'."""
    if isinstance(v, dt.datetime):
        return v.date()
    m = re.search(r"(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})", teks(v))
    if m and m[2].lower() in BULAN_ID:
        return dt.date(int(m[3]), BULAN_ID[m[2].lower()], int(m[1]))
    return None


class Sheet:
    """Isi sheet + informasi baris tersembunyi (hanya sheet yang diperlukan yang dibaca)."""

    def __init__(self, wb, nama):
        ws = wb[nama]
        self.nama = nama
        self.sembunyi = ws.sheet_state != "visible"
        self.c = {}
        ws.reset_dimensions()
        for row in ws.iter_rows():
            for x in row:
                if x.value is not None:
                    self.c[(x.row, x.column)] = x.value
        xml = wb._archive.read(ws._worksheet_path).decode("utf8", "ignore")
        self.baris_h = set()
        for t in re.findall(r"<row\b[^>]*>", xml):
            if re.search(r'\bhidden="(1|true)"', t):
                n = re.search(r'\br="(\d+)"', t)
                if n:
                    self.baris_h.add(int(n[1]))
        self.maxr = max((r for r, _ in self.c), default=0)
        self.maxc = max((k for _, k in self.c), default=0)

    def g(self, r, k):
        """Nilai sel, atau None kalau kosong."""
        return self.c.get((r, k))
