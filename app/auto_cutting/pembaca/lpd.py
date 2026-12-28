"""Pembaca LPD."""

import collections

from openpyxl import Workbook

from ..nama import angka, kosong, teks


def baca_lpd(wb: Workbook) -> dict[str, float]:
    """Jumlahkan qty per model dari sheet PO Details."""
    ws = wb["PO Details"]
    ws.reset_dimensions()
    idx = None
    q = collections.OrderedDict()
    for row in ws.iter_rows(values_only=True):
        if idx is None:
            u = [teks(v).upper() for v in row]
            if "MODEL NAME" in u and "QTY" in u:
                idx = (u.index("MODEL NAME"), u.index("QTY"))
            continue
        if len(row) > max(idx) and not kosong(row[idx[0]]):
            q[teks(row[idx[0]])] = q.get(teks(row[idx[0]]), 0) + angka(row[idx[1]])
    return dict(sorted(q.items()))
