"""Pintu masuk file Excel: kenali jenisnya, lalu pakai pembaca yang sesuai."""

import openpyxl
from openpyxl import Workbook

from ..nama import sheet_data_cutting, teks
from ..report.acuan import ringkas_report
from .daily import baca_daily
from .lpd import baca_lpd
from .padanan import baca_padanan


def kenali(wb: Workbook) -> str | None:
    """Kenali jenis file dari nama dan isi sheet: LPD, REPORT, PADANAN, huruf gedung, atau None."""
    n = {s.strip().upper(): s for s in wb.sheetnames}
    if "PO DETAILS" in n:
        return "LPD"
    if sheet_data_cutting(wb.sheetnames):
        return "REPORT"
    if "PADANAN" in n:
        return "PADANAN"
    if any(s.startswith("COM LAS") for s in n):
        return "A"
    if "COMELZ&LASER" in n:
        return "C"
    if "COMELZ A" in n:
        return "D"
    if "COMELZ" in n:
        ws = wb[n["COMELZ"]]
        ws.reset_dimensions()
        isi = ""
        for row in ws.iter_rows(max_row=3, max_col=12, values_only=True):
            isi += " ".join(teks(v).upper() for v in row if v is not None) + " "
        if "BUILDING H" in isi:
            return "H"
        if "LAPORAN HASIL POTONG MESIN COMELZ" in isi:
            return "E"
    return None


def baca_file(path: str) -> dict:
    """Kenali satu file Excel dan ambil isinya: {jenis, ...} yang bisa disimpan sebagai JSON."""
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        jn = kenali(wb)
        if jn is None:
            raise ValueError(
                "Jenis file tidak dikenali. Yang bisa dibaca: LPD, report bulanan, daily Gedung A/C/D/E/H, dan padanan nama."
            )
        if jn == "LPD":
            q = {k: v for k, v in baca_lpd(wb).items() if v}
            if not q:
                raise ValueError("Sheet PO Details ada, tetapi qty per modelnya tidak terbaca.")
            return dict(jenis="LPD", lpd=q)
        if jn == "PADANAN":
            return dict(jenis="PADANAN", padanan=baca_padanan(wb))
        if jn != "REPORT":
            x = baca_daily(wb, jn)
            if not x:
                raise ValueError(
                    f"Terbaca sebagai daily Gedung {jn}, tetapi tidak ada baris datanya. Cek apakah formatnya berubah."
                )
            for y in x:
                y["tgl"] = y["tgl"].isoformat() if y["tgl"] else None
            return dict(jenis=jn, baris=x)
    finally:
        wb.close()
    return dict(jenis="REPORT", acuan=ringkas_report(path))
