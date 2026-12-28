"""Pembuat file tiruan (LPD, report, daily, PFC) untuk tes. Tidak memakai data pabrik."""

import datetime as dt
import os
import zipfile

import openpyxl
import pymupdf
from openpyxl.chart import BarChart, Reference
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Font, PatternFill

BULAN = "2026-11"
HIJAU = PatternFill("solid", fgColor="FF00B050")
HIJAU_MUDA = PatternFill("solid", fgColor="FF92D050")
MERAH = PatternFill("solid", fgColor="FFFF0000")


def _simpan(wb, path):
    wb.save(path)
    return str(path)


def _lengkapi_shared_strings(path):
    """Report dari Excel selalu punya sharedStrings.xml, sedangkan openpyxl bisa tidak menulisnya."""
    nama = "xl/sharedStrings.xml"
    with zipfile.ZipFile(path) as z:
        isi = {n: z.read(n) for n in z.namelist()}
    if nama in isi:
        return
    ss = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    isi[nama] = f'<?xml version="1.0" encoding="UTF-8"?><sst xmlns="{ss}"/>'.encode()
    jenis = "application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings"
    for bagian, tutup, tambahan in [
        ("[Content_Types].xml", "</Types>", f'<Override PartName="/{nama}" ContentType="{jenis}"/>'),
        (
            "xl/_rels/workbook.xml.rels",
            "</Relationships>",
            f'<Relationship Type="{rel}" Target="sharedStrings.xml" Id="rIdSS"/>',
        ),
    ]:
        isi[bagian] = isi[bagian].decode().replace(tutup, tambahan + tutup).encode()
    sementara = f"{path}.tmp"
    with zipfile.ZipFile(sementara, "w", zipfile.ZIP_DEFLATED) as z:
        for n, b in isi.items():
            z.writestr(n, b)
    os.replace(sementara, path)


def lpd(path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "PO Details"
    ws.append(["PO", "Model Name", "Qty"])
    for baris in [
        ("1", "RUNFALCON 6 M", 1000),
        ("2", "RUNFALCON 6 M", 500),
        ("3", "RUNFALCON 6 M WIDE", 300),
        ("4", "SAMBA XYZ M", 200),
        ("5", "DURAMO 11 W", 100),
        ("6", "RUNFALCON 6 M EXTRA WIDE", 50),
    ]:
        ws.append(baris)
    return _simpan(wb, path)


def report(path, nama_dc="Data Cutting"):
    """Report acuan bulan Oktober dengan empat sheet dan satu grafik."""
    wb = openpyxl.Workbook()
    bl = wb.active
    bl.title = "Oktober"
    blok = {
        "RUNFALCON 6 M": [("Vamp", 2, "E"), ("Tongue", 2, "F"), ("Heel Lat", 2, "G"), ("Heel Med", 2, "G")],
        "RUNFALCON 6 M WIDE": [("Vamp", 2, "E"), ("Tongue", 2, "G")],
        "GAZELLE U": [("Vamp", 2, "E"), ("Eyestay", 4, "F")],
    }
    n, total = 6, {}
    for nama, komp in blok.items():
        awal = n
        for i, (k, pcs, dev) in enumerate(komp, 1):
            bl[f"B{n}"], bl[f"C{n}"], bl[f"D{n}"] = i, k, pcs
            for kolom in "EFGHIJKLM":
                bl[f"{kolom}{n}"].font = Font(bold=False)
            for kolom in (dev, "H" if dev == "E" else "J", "M"):
                bl[f"{kolom}{n}"] = "x"
                bl[f"{kolom}{n}"].font = Font(bold=True)
            n += 1
        bl[f"B{n}"] = nama
        bl[f"B{n}"].fill = HIJAU
        bl.merge_cells(f"B{n}:C{n}")
        bl[f"D{n}"] = f"=SUM(D{awal}:D{n - 1})"
        for kolom in "EFGHIJKLM":
            bl[f"{kolom}{n}"] = f"=SUBTOTAL(3,{kolom}{awal}:{kolom}{n - 1})"
        bl[f"O{n}"], bl[f"P{n}"] = f"=B{n}", f"=D{n}"
        for kolom, p, q in (("Q", "E", "F"), ("R", "H", "I"), ("S", "K", "L")):
            bl[f"{kolom}{n}"] = f"=SUM({p}{n}:{q}{n})*2"
        bl[f"T{n}"] = f"=(K{n}+L{n})*2/D{n}"
        total[nama] = n
        n += 1
    # rentang yang sengaja salah, harus diperbaiki aplikasi
    bl[f'D{total["RUNFALCON 6 M WIDE"]}'] = (
        f'=SUM(D{total["RUNFALCON 6 M WIDE"] - 1}:D{total["RUNFALCON 6 M WIDE"] - 1})'
    )
    bl.conditional_formatting.add(
        f"E6:M{n - 1}", FormulaRule(formula=['NOT(ISERROR(SEARCH("x",E6)))'], fill=HIJAU_MUDA)
    )

    dc = wb.create_sheet(nama_dc)
    dc["B4"], dc["C5"], dc["H4"] = "MODEL NAME", "October", "QTY"
    n = 6
    for nama, qty in [
        ("RUNFALCON 6 M", 900),
        ("RUNFALCON 6 M WIDE", 200),
        ("GAZELLE U", None),
        ("DURAMO 11 W", 70),
    ]:
        dc[f"B{n}"] = nama
        rujuk = total.get(nama, total["RUNFALCON 6 M"])
        for kolom, p in zip("DEFG", "PQRS"):
            dc[f"{kolom}{n}"] = f"=Oktober!{p}{rujuk}"
        if qty:
            dc[f"H{n}"] = qty
        else:
            dc[f"C{n}"] = "NOT RUNNING"
            dc[f"B{n}"].fill = MERAH
        for kolom, p in (("L", "F"), ("N", "G"), ("P", "D")):
            dc[f"{kolom}{n}"] = f"=+{p}{n}*H{n}"
        n += 1
    dc[f"B{n}"] = "GRAND TOTAL"
    for kolom in "DEFGHLNP":
        dc[f"{kolom}{n}"] = f"=SUM({kolom}6:{kolom}{n - 1})"
    dc["J6"] = f"=SUMPRODUCT(E6:E{n - 1},H6:H{n - 1})/P{n}"
    dc[f"L{n + 1}"], dc[f"N{n + 1}"] = f"=L{n}/P{n}", f"=N{n}/P{n}"

    sm = wb.create_sheet("Summary")
    sm["D4"] = "Oct"
    sm["C5"], sm["C6"], sm["C7"] = "Dev", "IE", "Actual"
    sm["D5"], sm["D6"], sm["D7"] = (
        f"='{nama_dc}'!J6",
        f"='{nama_dc}'!L{n + 1}",
        f"='{nama_dc}'!N{n + 1}",
    )
    sm["T12"] = "Reduce Cutpiece On October-26"
    for i in range(4):
        sm[f"T{13 + i}"], sm[f"U{13 + i}"] = f"='{nama_dc}'!B{6 + i}", f"='{nama_dc}'!C{6 + i}"
    sm["U17"] = "=COUNTA(U13:U16)"
    grafik = BarChart()
    grafik.add_data(Reference(sm, min_col=4, min_row=4, max_row=7), titles_from_data=True)
    sm.add_chart(grafik, "F4")

    am = wb.create_sheet("ALL Monthly")
    for i, kolom in enumerate("CDEFGHIJKLMN", 1):
        am[f"{kolom}3"] = f"Bulan {i}"
        for r in (4, 5, 6):
            am[f"{kolom}{r}"] = f"=Summary!D{r + 1}" if i == 10 else i / 100
    _simpan(wb, path)
    _lengkapi_shared_strings(path)
    return str(path)


def _tabel(ws, judul, tgl, baris, hasil="HASIL"):
    ws.append([None, judul])
    ws.append([None, "TGL", tgl])
    ws.append(["NO", "MODEL", "KOMPONEN"] + ([hasil] if hasil else []))
    for i, b in enumerate(baris, 1):
        ws.append([i, *b])


def daily_a(path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "COM LAS 1"
    _tabel(
        ws,
        "DAILY COMELZ",
        dt.datetime(2026, 11, 2),
        [
            ("RUNFALCON 6.0 M/W", "VAMP", 1),  # qty 1 tetap x; WIDE tidak ikut
            (None, "Tongue", 0),  # hasil 0 = tidak jalan
            ("RUNFALCON 6 M", "HEEL LATERAL", "rusak"),
            ("MODEL ANEH", "Vamp", 5),
            ("GAZELLE UNX", "Vamp", 7),  # ada di report, tidak ada di LPD
        ],
    )
    s = wb.create_sheet("COM LAS 2")
    _tabel(s, "DAILY COMELZ", dt.datetime(2026, 11, 2), [("RUNFALCON 6 M WIDE", "Tongue", 9)])
    s.sheet_state = "hidden"
    return _simpan(wb, path)


def daily_c(path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "COMELZ&LASER"
    _tabel(
        ws, "DAILY LASER", "3 November 2026", [("RUNFALCON 6 M", "Tongue", 40), ("RUNFALCON 6 M", "Vamp", 10)]
    )
    g = wb.create_sheet("GBOS 1")
    _tabel(g, "DAILY GBOS", "3 November 2026", [("RUNFALCON 6 M", "Heel Med", 3), (None, None, 4)])
    return _simpan(wb, path)


def daily_d(path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "COMELZ A"
    _tabel(ws, "DAILY COMELZ", dt.datetime(2026, 11, 4), [("DURAMO 11 W", "Vamp", 12)], "TOTAL")
    d = wb.create_sheet("DATA")
    d.append(["TANGGAL", "MC", "MODEL", "COMPONENT", "HASIL"])
    d.append([dt.datetime(2026, 11, 4), "LASER", "SAMBA XYZ M", "Toe Cap", 6])
    d.append([dt.datetime(2026, 10, 4), "LASER", "SAMBA XYZ M", "Quarter", 6])  # di luar bulan
    d.append([dt.datetime(2026, 11, 4), "EMMA", "SAMBA XYZ M", "Quater", 6])  # salah tulis
    return _simpan(wb, path)


def daily_e(path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "COMELZ"
    _tabel(
        ws,
        "LAPORAN HASIL POTONG MESIN COMELZ",
        dt.datetime(2026, 11, 5),
        [("RUNFALCON 6 M/W/WIDE", "Tongue")],
        hasil=None,
    )
    s = wb.create_sheet("LASER")
    _tabel(s, "DAILY LASER", dt.datetime(2026, 11, 5), [("RUNFALCON 6 M WIDE", "Vamp", 8)])
    s.sheet_state = "hidden"
    return _simpan(wb, path)


def daily_h(path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "COMELZ"
    ws.append([None, "BUILDING H"])
    ws.append([None, "DATE", dt.datetime(2026, 11, 6)])
    ws.append([None, "MC", "NO", "MODEL", "COMPONENT", "TOTAL"])
    ws.append([None, "EMMA 1", 1, "RUNFALCON 6 M", "Heel L/M", 15])
    ws.append([None, None, 2, "RUNFALCON 6 M", "Vamp", 5])
    ws.append([None, None, 3, None, "Vamp", 5])  # model kosong
    ws.append([None, "SUMMARY"])
    ws.append([None, None, 4, "RUNFALCON 6 M", "Tongue", 5])
    ws.row_dimensions[5].hidden = True
    return _simpan(wb, path)


def pfc(path, judul_mesin="CUTT. MACHINE"):
    """PFC satu halaman: Toe Cap di Laser, Quarter di Comelz, Lining tanpa mesin."""
    pdf = pymupdf.open()
    hal = pdf.new_page(width=800, height=600)
    tulis = lambda x, y, t: hal.insert_text((x, y), t, fontsize=8)
    tulis(50, 40, "CUTTING DIE SPECIFICATION")
    tulis(100, 60, "COMPONENT NAME")
    tulis(300, 60, "PIECE")
    komp = [("Toe Cap", 2, "LASER"), ("Quarter", 4, "COMELZ CM"), ("Lining", 2, "")]
    for i, (nama, pcs, mesin) in enumerate(komp, 1):
        y = 60 + 20 * i
        tulis(60, y, str(i))
        tulis(100, y, nama)
        tulis(305, y, str(pcs))
        x = 60 + 200 * (i - 1)
        tulis(x, 200, str(i))
        tulis(x + 30, 200, nama)
        if mesin:
            tulis(x + 20, 240, judul_mesin)
            tulis(x + 20, 255, mesin)
    pdf.save(str(path))
    return str(path)


DAILY = dict(A=daily_a, C=daily_c, D=daily_d, E=daily_e, H=daily_h)


def buat_semua(folder):
    """Buat semua file contoh. Hasil: {nama: path}."""
    out = dict(
        lpd=lpd(folder / "lpd.xlsx"), report=report(folder / "report.xlsx"), pfc=pfc(folder / "pfc.pdf")
    )
    for gedung, buat in DAILY.items():
        out[gedung] = buat(folder / f"daily_{gedung}.xlsx")
    return out
