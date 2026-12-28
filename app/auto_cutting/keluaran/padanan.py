"""Ekspor kamus padanan nama."""

import openpyxl
from openpyxl.worksheet.datavalidation import DataValidation

from .tabel import KUN, lembar


def tulis_padanan(daftar, f):
    """Tulis kamus padanan nama ke Excel."""
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    ur = sorted(daftar, key=lambda r: (r["ok"] in ("OK", "ABAIKAN"), r["jenis"], r["model"], r["nama"]))
    ws = lembar(
        wb,
        "PADANAN",
        [
            "Jenis",
            "Model (berlaku untuk M/W/WIDE)",
            "Nama di file",
            "Padanan (pisahkan dengan ;)",
            "Konfirmasi",
            "Contoh lokasi",
        ],
        [[r["jenis"], r["model"], r["nama"], r["padanan"], r["ok"], r["contoh"]] for r in ur],
        [15, 32, 34, 60, 13, 80],
    )
    dv = DataValidation(type="list", formula1='"OK,ABAIKAN"', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(f"E2:E{len(ur) + 200}")
    for i, r in enumerate(ur, 2):
        if r["ok"] not in ("OK", "ABAIKAN"):
            ws.cell(i, 5).fill = KUN
    wb.save(f)
    return f
