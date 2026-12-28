"""Alat bantu membuat sheet Excel berisi tabel."""

import datetime as dt

from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

HD = PatternFill("solid", fgColor="1F3A5F")

KUN = PatternFill("solid", fgColor="FFF2CC")

HIJ = PatternFill("solid", fgColor="E2F0D9")

BIR = PatternFill("solid", fgColor="DDEBF7")

MER = PatternFill("solid", fgColor="FBE0DD")


def aman(v: object) -> object:
    """Cegah teks berawalan '=' terbaca sebagai rumus."""
    return None if v == "" else " " + v if isinstance(v, str) and v.startswith("=") else v


def lembar(wb, nama, kolom, baris, lebar):
    """Buat sheet berisi tabel dengan judul kolom, filter, dan lebar kolom."""
    ws = wb.create_sheet(nama)
    for j, k in enumerate(kolom, 1):
        c = ws.cell(1, j, k)
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = HD
        c.alignment = Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[get_column_letter(j)].width = lebar[j - 1]
    for i, b in enumerate(baris, 2):
        for j, v in enumerate(b, 1):
            c = ws.cell(i, j, aman(v))
            if isinstance(v, (int, float)):
                c.number_format = "#,##0"
            if isinstance(v, dt.date):
                c.number_format = "dd/mm/yyyy"
    ws.freeze_panes = "A2"
    if baris:
        ws.auto_filter.ref = f"A1:{get_column_letter(len(kolom))}{len(baris) + 1}"
    return ws
