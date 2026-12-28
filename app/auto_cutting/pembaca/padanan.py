"""Pembaca file padanan nama."""

from openpyxl import Workbook

from ..nama import teks


def baca_padanan(wb: Workbook) -> list[dict]:
    """Baca file padanan nama (padanan_nama.xlsx)."""
    out = []
    ws = wb["PADANAN"]
    ws.reset_dimensions()
    for i, row in enumerate(ws.iter_rows(values_only=True)):
        row = [teks(v) for v in list(row)[:6]] + [""] * 6
        if i == 0 or not row[2]:
            continue
        out.append(
            dict(
                jenis=row[0].upper(),
                model=row[1],
                nama=row[2],
                padanan=row[3],
                ok=row[4].upper(),
                contoh=row[5],
            )
        )
    return out
