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


def pfc_gabung(
    path,
    geser_judul=0,
    spasi=12,
    huruf=8,
    judul=None,
    label="Cutting Machine",
    pemisah="-",
    lapis="",
    aneh=None,
):
    """PFC dengan judul kotak menyatu ("1- Eyestay Lining"), empat kotak per baris.

    aneh = (label per baris, geser label, geser mesin) khusus untuk kotak nomor 2.
    """
    pdf = pymupdf.open()
    hal = pdf.new_page(width=840, height=800)
    tulis = lambda x, y, t: hal.insert_text((x, y), t, fontsize=huruf)
    tulis(50, 40, "CUTTING DIE SPECIFICATION")
    tulis(100, 60, "COMPONENT NAME")
    tulis(300, 60, "PIECE")
    umum = ["Traveling (Atom)", "Side Arm (Beam)"]
    komp = [
        ("Eyestay Lining", [*umum, "Comelz"]),
        ("Tongue", [*umum, "Win Wings"]),
        ("3 Stripes Lat/Med", [*umum, "Comelz"]),
        ("Collar Lining", umum),
        ("Collar Padding", [*umum, "Comelz"]),
        ("Heel Cap", [*umum, "PT -- CONFIDENTIAL-- don't COPY"]),
        ("Insole", ["USMC", *umum]),
    ]
    for i, (nama, mesin) in enumerate(komp, 1):
        tulis(60, 60 + 20 * i, str(i))
        tulis(100, 60 + 20 * i, nama)
        tulis(305, 60 + 20 * i, "2")
        x = 40 + 200 * ((i - 1) % 4)
        y = 260 + 200 * ((i - 1) // 4)
        bawaan = f"{i}{pemisah} {nama}" if i == 1 else f"{i}{pemisah}{nama}"
        tulis(x + geser_judul, y, (judul or {}).get(i, bawaan))
        labelnya, geser_label, geser_mesin = aneh if aneh and i == 2 else ([label], 0, 0)
        for n, bagian in enumerate(labelnya):
            tulis(x + 5 + geser_label, y + 80 - 9 * (len(labelnya) - 1 - n), bagian)
        tulis(x + 110, y + 80, "Max. Layer")
        for n, m in enumerate(mesin, 1):
            tulis(x + 5 + geser_mesin, y + 80 + spasi * n, m + lapis)
            tulis(x + 125, y + 80 + spasi * n, "4")
        tulis(x + 5, y + 180, "Material Per Layer 5 Meter")
    pdf.save(str(path))
    return str(path)


TABEL = [  # (nama, pcs, mesin ketiga di kotaknya)
    ("Heel Tab", 2, "Comelz"),
    ("Heel Tab 2", 2, "Swing Arm"),
    ("Quarter", 2, "Comelz"),
    ("Quarter Patch (First C/D)", 2, "Laser"),
    ("Quarter Patch (Second C/D)", 2, "Swing Arm"),
    ("2 Logo Lateral/ Medial", 4, "Comelz"),
]


def pfc_nomor_kacau(path, nomor, geser=0):
    """PFC dua halaman; kolom nomor tabel di halaman pertama diganti `nomor` (None = tidak ada).

    Teks "3 Quarter" berarti nomornya menempel ke nama. geser = nama tidak sejajar dengan nomornya.
    """
    pdf = pymupdf.open()
    for awal, komp in ((1, TABEL), (7, [("Eyestay", 2, "Comelz")])):
        hal = pdf.new_page(width=840, height=600)
        tulis = lambda x, y, t: hal.insert_text((x, y), t, fontsize=8)
        tulis(50, 30, "CUTTING DIE SPECIFICATION")
        tulis(40, 50, "No.")
        tulis(90, 50, "COMPONENT NAME")
        tulis(230, 50, "PIECE/PRS")
        for i, (nama, pcs, mesin) in enumerate(komp):
            no, y = awal + i, 70 + 16 * i
            tertulis = nomor[i] if awal == 1 else str(no)
            menempel = tertulis and " " in tertulis
            if tertulis:
                tulis(44, y, tertulis)
            if not menempel:
                tulis(80, y + (geser if i > 1 else 0), nama)
            for n in range(15):
                tulis(300 + 25 * n, y, "*")
            tulis(245, y + (geser if i > 1 else 0), str(pcs))
            x, atas = 40 + 260 * (i % 3), 200 + 190 * (i // 3)
            tulis(x, atas, str(no))
            tulis(x + 40, atas, nama)
            tulis(x + 10, atas + 60, "Cutt. Machine")
            tulis(x + 110, atas + 60, "Max. Layer")
            for n, m in enumerate(["SideArm (Beam)", "Travelling (Atom)", mesin], 1):
                tulis(x + 5, atas + 60 + 12 * n, m)
                tulis(x + 125, atas + 60 + 12 * n, "4")
            tulis(x + 5, atas + 130, "MATERIAL PER LAYER 5 METER")
    pdf.save(str(path))
    return str(path)


KOTAK = [  # (nomor, nama per baris, pcs, mesin, cutting dies)
    (19, ["TONGUE PADDING"], 2, ["TRAVELLING (ATOM)", "SIDEARM (BEAM)", "COMELZ"], "OSC COMELZ"),
    (20, ["TONGUE OVERLAY", "(FIRST C/D)"], 2, ["THOMPSON", "SWING ARM"], "OSC COMELZ"),
    (21, ["3 STRIPES LATERAL"], 4, ["TRAVELLING (ATOM)", "LASER"], "OSC"),
    (22, ["COLLAR LINING"], 2, ["TRAVELLING (ATOM)", "SIDEARM (BEAM)", "COMELZ"], "OSC COMELZ"),
    (23, ["HEEL CAP LOGO &", "LOGO BACKER"], 1, ["SIDEARM (BEAM)"], "OSC COMELZ"),
]


def pfc_kotak(path, putar=0, nama_di_bawah=False, jarak=60):
    """PFC tanpa tabel daftar: tiga kotak per baris, label COMPONENT / NAME ditulis dua baris."""
    pdf = pymupdf.open()
    hal = pdf.new_page(width=842, height=700)

    def tulis(x, y, t):
        titik = pymupdf.Point(x, y) * hal.derotation_matrix
        hal.insert_text(titik, t, fontsize=7, rotate=putar)

    if putar:
        hal.set_mediabox(pymupdf.Rect(0, 0, 700, 842))
        hal.set_rotation(putar)
    for i, (no, nama, pcs, mesin, dies) in enumerate(KOTAK):
        x, y = 30 + 265 * (i % 3), 60 + 300 * (i // 3)
        atas = y + 200 if nama_di_bawah else y
        tulis(x, atas, "COMPONENT")
        tulis(x + 10, atas + 9, "NAME")
        tulis(x + 55, atas + 5, str(no))
        for n, bagian in enumerate(nama):
            tulis(x + 75, atas + 9 * n + (0 if len(nama) > 1 else 5), bagian)
        tulis(x + 190, atas, "PIECE")
        tulis(x + 190, atas + 9, "/PCS")
        tulis(x + 225, atas + 5, str(pcs))
        tulis(x, y + 25, "CUTTING DIES")
        tulis(x + 70, y + 25, dies)
        tabel = y + jarak
        tulis(x, tabel - 14, "MATERIAL PER LAYER 5 METER")
        tulis(x + 10, tabel, "CUTT. MACHINE")
        tulis(x + 100, tabel - 4, "MAX.")
        tulis(x + 98, tabel + 5, "LAYER")
        for n, m in enumerate(mesin, 1):
            tulis(x + 5, tabel + 5 + 12 * n, m)
            tulis(x + 107, tabel + 5 + 12 * n, "4")
        tulis(x + 5, tabel + 90, "6 6T 7 7T 8 8T")
    tulis(30, 670, "CUTTING DIES NAME : RUNFALCON 6.5 EXTRA WIDE WR M")
    tulis(400, 670, "PAGE : 4 - 3")
    tulis(600, 670, "Cutting Die Specification (3)")
    pdf.save(str(path))
    return str(path)


IE = [
    ("COMELZ", ["Vamp", "Heel L/M (1st Cut)"]),
    ("BEAM PRESS", ["Tongue Up"]),
    ("LASER", ["Logo"]),
    ("SKIVING", ["Vamp"]),
]


def ie(path, tata="biasa", model="RUNFALCON 6 M", isi=IE):
    """File IE. tata "biasa": mesin digabung per kelompok. "lain": kolom dan judulnya berbeda."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Cutting"
    if tata == "biasa":
        ws["C4"], ws["E4"], ws["C5"], ws["E5"] = "Model", model, "Article", "Reguler"
        ws["C11"], ws["D11"], ws["E11"] = "MACHINE", "NO", "COMPONENT"
        n = 13
        for mesin, komp in isi:
            for i, k in enumerate(komp):
                ws[f"C{n}"], ws[f"E{n}"] = None if i else mesin, k
                n += 1
        ws[f"E{n}"] = "Tersembunyi"
        ws.row_dimensions[n].hidden = True
        ws[f"C{n + 1}"], ws[f"C{n + 2}"], ws[f"E{n + 2}"] = "TOTAL", "COMELZ", "Ringkasan"
    else:
        ws["A1"] = f"Model : {model}"
        ws["B3"], ws["F4"] = "NAMA KOMPONEN", "MESIN"
        baris = [(m, k) for m, komp in isi for k in komp]
        for n, (mesin, k) in enumerate(baris, 5):
            ws[f"B{n}"], ws[f"F{n}"] = k, mesin
    for judul, status in (("Lama", "hidden"), ("Bank Data", "visible")):
        x = wb.create_sheet(judul)
        x.append(["Machine", "Component"])
        x.append(["LASER", "Vamp"])
        x.sheet_state = status
    return _simpan(wb, path)


DAILY = dict(A=daily_a, C=daily_c, D=daily_d, E=daily_e, H=daily_h)


def buat_semua(folder):
    """Buat semua file contoh. Hasil: {nama: path}."""
    out = dict(
        lpd=lpd(folder / "lpd.xlsx"), report=report(folder / "report.xlsx"), pfc=pfc(folder / "pfc.pdf")
    )
    for gedung, buat in DAILY.items():
        out[gedung] = buat(folder / f"daily_{gedung}.xlsx")
    return out
