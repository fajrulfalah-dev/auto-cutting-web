"""File pengecekan Cek_Data_YYYY-MM.xlsx."""

import collections
import os

import openpyxl
from openpyxl.styles import Alignment, Font

from ..aturan import GEDUNG
from ..nama import urai_model
from .tabel import BIR, HD, HIJ, MER, aman, lembar


def tulis_cek(S: dict, keluar: str) -> str:
    """Tulis Cek_Data_YYYY-MM.xlsx untuk memeriksa asal tiap angka. Hasil: path file."""
    H = S["hasil"]
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    n = collections.Counter(h["a"] for h in H)
    ws = wb.create_sheet("Ringkasan")
    ws.column_dimensions["A"].width = 60
    for k, l in zip("BCDE", (24, 44, 12, 16)):
        ws.column_dimensions[k].width = l
    for b in [
        ("Pengecekan report auto cutting", S["bulan"]),
        (),
        ("Rasio Dev", S["rasio"][0]),
        ("Rasio IE", S["rasio"][1]),
        ("Rasio Actual", S["rasio"][2]),
        (),
        ("Model di LPD", len(S["lpd"])),
        ("Total qty LPD", sum(S["lpd"].values())),
        ("Komponen OKC", n["OKC"]),
        ("Komponen Laser", n["Laser"]),
        ("Komponen Manual", n["Manual"]),
        ("Model baru dari PFC / disamakan", len(S["baru"])),
        ("Peringatan", len(S["warn"])),
        (),
        ("File", "Jenis", "Tanggal / sheet", "Baris", "Total qty"),
    ]:
        ws.append(list(b))
    h = ws.max_row
    ws["A1"].font = Font(bold=True, size=14)
    for j in range(1, 6):
        ws.cell(h, j).font = Font(bold=True, color="FFFFFF")
        ws.cell(h, j).fill = HD
    for b in S["berkas"]:
        ws.append([aman(v) for v in b])
    for r in ws.iter_rows(min_row=3, min_col=2):
        for c in r:
            if isinstance(c.value, (int, float)):
                c.number_format = "0.00%" if c.row in (3, 4, 5) else "#,##0"
                c.alignment = Alignment(horizontal="left" if c.column == 2 else "right")
    ws = lembar(
        wb,
        "Asal Data",
        [
            "Model (LPD)",
            "Komponen",
            "Pcs",
            "Dev",
            "Actual",
            "Mesin",
            "Gedung",
            "Tanggal",
            "Qty daily",
            "File asal",
            "Actual di report acuan",
            "Catatan",
        ],
        [
            [
                x["model"],
                x["komp"],
                x["pcs"],
                x["dev"],
                x["a"],
                x["mesin"],
                x["ged"],
                x["tgl"],
                x["qty"],
                x["sumber"],
                x["lama"],
                "; ".join(
                    t
                    for t in (
                        "Gedung E tidak mencatat qty" if x["tanpa"] else "",
                        (
                            f'Memakai blok {x["blok"]}'
                            if urai_model(x["blok"]) != urai_model(x["model"])
                            else ""
                        ),
                    )
                    if t
                ),
            ]
            for x in H
        ],
        [34, 36, 6, 9, 9, 18, 9, 24, 11, 44, 14, 46],
    )
    for i, x in enumerate(H, 2):
        if x["a"] != "Manual":
            ws.cell(i, 5).fill = HIJ if x["a"] == "OKC" else BIR
        if x["lama"] and x["lama"] != x["a"]:
            ws.cell(i, 11).fill = MER
    rows = [
        [
            m,
            q,
            S["m2dc"].get(m, "(baris baru)"),
            S["m2blok"].get(m, "(belum ada, tidak dihitung di rasio)"),
            "; ".join(sorted(S["tak_cocok"].get(m, []))),
        ]
        for m, q in S["lpd"].items()
    ]
    ws = lembar(
        wb,
        "Model LPD",
        ["Model (LPD)", "Qty", "Baris Data Cutting", "Blok komponen", "Komponen daily belum dikenal"],
        rows,
        [36, 12, 36, 40, 50],
    )
    for i, b in enumerate(rows, 2):
        if b[2].startswith("("):
            ws.cell(i, 1).fill = HIJ
        if b[3].startswith("("):
            ws.cell(i, 4).fill = MER
    ws = lembar(
        wb,
        "Kelengkapan Daily",
        ["Tanggal"] + ["Gedung " + g for g in GEDUNG],
        [
            [f'{d:02d}/{S["bulan"][5:]}'] + ["ada" if d in S["ada"][g] else "" for g in GEDUNG]
            for d in S["hari"]
        ],
        [12] + [11] * len(GEDUNG),
    )
    for r in ws.iter_rows(min_row=2, min_col=2):
        for c in r:
            c.fill = HIJ if c.value else MER
    lembar(
        wb,
        "Data Daily",
        [
            "Tanggal",
            "Gedung",
            "Mesin",
            "Model di daily",
            "Komponen di daily",
            "Qty",
            "Jadi model",
            "Jadi komponen",
            "File",
            "Sheet",
            "Baris",
        ],
        [
            [
                x["tgl"],
                x["ged"],
                x["mesin"],
                x["model"],
                x["komp"],
                x["qty"],
                "; ".join(sorted({a for a, _ in x["hasil"]})),
                "; ".join(sorted({b for _, b in x["hasil"]})),
                x["file"],
                x["sheet"],
                x["baris"],
            ]
            for x in S["data"]
        ],
        [12, 8, 11, 32, 30, 10, 46, 40, 40, 16, 8],
    )
    lembar(
        wb, "Peringatan", ["Kategori", "Keterangan", "Lokasi"], [list(p) for p in S["warn"]], [24, 100, 70]
    )
    f1 = os.path.join(keluar, f'Cek_Data_{S["bulan"]}.xlsx')
    wb.save(f1)
    return f1
