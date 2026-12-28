"""Alur lengkap lewat API: unggah, model baru, nama, report."""

import datetime as dt
import io
import os
import pathlib
import zipfile

import openpyxl
import pytest

import contoh
from auto_cutting.konfigurasi import Konfigurasi
from auto_cutting.pembaca import baca_file, baca_pfc
from auto_cutting.pembaca.pfc import _singkatan
from auto_cutting.pembersihan import bersihkan_daily
from auto_cutting.report import Report
from auto_cutting.web import buat_aplikasi
from contoh import BULAN

API = f"/api/bulan/{BULAN}"
HEADER = {"X-Aplikasi": "auto-cutting"}
SAMBA, LEBAR = "SAMBA XYZ M", "RUNFALCON 6 M EXTRA WIDE"


class Klien:
    """Pembungkus kecil test client yang memastikan tiap langkah berhasil."""

    def __init__(self, app):
        self.c = app.test_client()
        self.post("/api/masuk", password="uji")

    def post(self, url, status=200, **data):
        r = self.c.post(url, json=data, headers=HEADER)
        assert r.status_code == status, r.get_json()
        return r.get_json()

    def kirim(self, url, path):
        path = pathlib.Path(path)
        r = self.c.post(url, headers=HEADER, data={"file": (io.BytesIO(path.read_bytes()), path.name)})
        assert r.status_code == 200, r.get_json()
        return r.get_json()

    def unggah(self, path):
        i = self.kirim(f"{API}/unggah", path)["baru"][0]["id"]
        return self.post(f"{API}/baca/{i}")

    def lihat(self):
        return self.c.get(API).get_json()

    def unduh(self, jenis):
        return self.c.get(f"{API}/unduh/{jenis}").data


def test_wajib_masuk_dan_header(app):
    c = app.test_client()
    assert c.get(API).status_code == 401
    assert c.post("/api/masuk", json={"password": "uji"}).status_code == 403
    assert c.post("/api/masuk", json={"password": "x"}, headers=HEADER).status_code == 400


def test_kunci_sesi_bukan_teks_tetap_jalan(tmp_path):
    kunci = tmp_path / "kunci_sesi.txt"
    kunci.write_bytes(b"\x9b\x00\xff\x81acak")
    k = Klien(buat_aplikasi(Konfigurasi(data_dir=str(tmp_path), password="uji")))
    assert k.c.get(API).status_code == 200
    assert kunci.read_bytes() == b"\x9b\x00\xff\x81acak"


def test_halaman_tanpa_cdn(app):
    c = app.test_client()
    for url in ("/", "/static/app.js", "/static/gaya.css"):
        r = c.get(url)
        assert r.status_code == 200
        assert "http://" not in r.text and "https://" not in r.text


@pytest.mark.parametrize("gedung", "ACDEH")
def test_daily_dikenali(berkas, gedung):
    assert baca_file(berkas[gedung])["jenis"] == gedung


@pytest.mark.parametrize("sheet, isi", [("Produksi 02", "Produksi 02"), ("COMELZ", "BUILDING H")])
def test_pesan_jenis_tidak_dikenali(tmp_path, sheet, isi):
    wb = openpyxl.Workbook()
    wb.active.title = sheet
    wb.save(tmp_path / "lain.xlsx")
    with pytest.raises(ValueError, match=isi):
        baca_file(str(tmp_path / "lain.xlsx"))


def test_daily_c_nama_sheet_lain_dan_tabel_tidak_sejajar(tmp_path):
    """Sheet "COMELZ LASER" dan "G BOS"; tabel malam mulai saat tabel pagi belum selesai."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "COMELZ LASER"
    kiri = {
        2: ["TGL :", dt.datetime(2026, 11, 2)],
        3: ["DAILY LASER SHIFT PAGI"],
        4: ["NO", "MODEL", "KOMPONEN", "HASIL"],
    }
    kiri |= {
        5: [1, "A M", "Vamp", 5],
        6: [2, "B M", "Vamp", 5],
        7: [3, "C M", "Vamp", 5],
        8: [4, "D M", "Vamp", 5],
    }
    kiri |= {9: ["TOTAL", None, None, 20], 10: [None, "SHIFT PAGI", 0.9, 1]}
    kanan = {
        5: ["DAILY LASER SHIFT MALAM"],
        6: ["NO", "MODEL", "KOMPONEN", "HASIL"],
        7: [1, "X M", "Tongue", 5],
    }
    kanan |= {9: [2, "Y M", "Tongue", 5], 10: [3, "Z M", "Tongue", 5]}
    for awal, tabel in ((1, kiri), (9, kanan)):
        for r, isi in tabel.items():
            for k, v in enumerate(isi, awal):
                ws.cell(r, k, v)
    g = wb.create_sheet("G BOS")
    for isi in (
        ["LAPORAN POTONG GBOS"],
        ["NO MESIN", "MODEL", "KOMPONEN", "HASIL POTONG"],
        [1, "A M", "Toecap", 7],
    ):
        g.append(isi)
    wb.save(tmp_path / "c.xlsx")
    d = baca_file(str(tmp_path / "c.xlsx"))
    assert d["jenis"] == "C"
    assert sorted((x["mesin"], x["model"]) for x in d["baris"]) == [("GBOS", "A M")] + [
        ("LASER", f"{m} M") for m in "ABCDXYZ"
    ]


def _daily_d_baru(path, mesin, comelz="visible"):
    """Gedung D tanpa COMELZ A: semua mesin di DATA, rekapnya di sheet COMELZ."""
    wb = openpyxl.Workbook()
    d = wb.active
    d.title = "DATA"
    d.append([None, "TANGGAL", "Shift", "Model", "COMPONENT", "HASIL", "MC"])
    for mc, model, hasil in mesin:
        d.append([None, dt.datetime(2026, 11, 9), "Shift : 2", model, "Vamp", hasil, mc])
    s = wb.create_sheet("COMELZ")
    s["B5"] = "LAPORAN HASIL POTONG MESIN COMELZ"
    s.sheet_state = comelz
    wb.save(path)
    return path


def test_daily_d_comelz_dari_sheet_data(tmp_path):
    mesin = [("BEAM", "A M", 5), ("COMELZ", "B M", 7), ("COMELZ", "C M", 0), ("LASER", "D M", 3)]
    d = baca_file(str(_daily_d_baru(tmp_path / "d.xlsx", mesin)))
    assert d["jenis"] == "D"
    assert [(x["mesin"], x["model"], x["qty"], x["hidden"]) for x in d["baris"]] == [
        ("COMELZ", "B M", 7, False),
        ("COMELZ", "C M", 0, False),
        ("LASER", "D M", 3, False),
    ]
    d = baca_file(str(_daily_d_baru(tmp_path / "s.xlsx", mesin, comelz="hidden")))
    assert [x["hidden"] for x in d["baris"]] == [True, True, False]


def test_daily_d_tanpa_auto_cutting(app, tmp_path):
    """Hari tanpa OKC dan Laser tercatat ada di kalender, tanpa menambah data; dua shift bukan duplikat."""
    k = Klien(app)
    for shift in ("shift1.xlsx", "shift2.xlsx"):
        r = k.unggah(_daily_d_baru(tmp_path / shift, [("BEAM", shift, 5)]))
        assert r["jenis"] == "D" and r["ket"] == "Tidak ada OKC atau Laser" and "duplikat" not in r
    d = k.lihat()
    assert d["ada"]["D"] == [9] and d["jumlah_data"] == 0 and len(d["file"]) == 2


def test_daily_e_tanpa_qty_dan_sheet_tersembunyi(berkas):
    baris = baca_file(berkas["E"])["baris"]
    comelz = [x for x in baris if x["mesin"] == "COMELZ"]
    laser = [x for x in baris if x["mesin"] == "LASER"]
    assert comelz and all(x["qty"] is None and not x["qty_ada"] for x in comelz)
    assert laser and all(x["hidden"] for x in laser)


@pytest.mark.parametrize(
    "judul", ["Cutting Machine", "CUTTING MACHINE :", "Cutt. Machine", "Cutt Machine", "Cutt.Machine"]
)
def test_pfc_judul_mesin(tmp_path, judul):
    hasil = baca_pfc(contoh.pfc(tmp_path / "pfc.pdf", judul))
    assert [dev for _, _, dev, _ in hasil] == ["Laser", "OKC", "Manual"]


DEV_GABUNG = ["OKC", "OKC", "OKC", "Manual", "OKC", "Manual", "Manual"]


@pytest.mark.parametrize("geser, spasi, huruf", [(0, 12, 8), (60, 12, 8), (60, 24, 11)])
def test_pfc_judul_gabung(tmp_path, geser, spasi, huruf):
    hasil = baca_pfc(contoh.pfc_gabung(tmp_path / "pfc.pdf", geser, spasi, huruf))
    assert [dev for _, _, dev, _ in hasil] == DEV_GABUNG
    assert "USMC" in hasil[-1][3]
    assert not any("CONFIDENTIAL" in mesin for *_, mesin in hasil)


@pytest.mark.parametrize("pemisah", [".", ". "])
@pytest.mark.parametrize("label", ["Cutt Machine", "Cutt Machine Max."])
def test_pfc_judul_bertitik_label_tanpa_titik(tmp_path, pemisah, label):
    """Bentuk "5. Quarter Lining" dengan "Cutt Machine" dan lapisan "4/5 M"."""
    path = contoh.pfc_gabung(tmp_path / "pfc.pdf", label=label, pemisah=pemisah, lapis=" 4/5 M")
    hasil = baca_pfc(path)
    assert [dev for _, _, dev, _ in hasil] == DEV_GABUNG
    assert hasil[0][3] == "Traveling (Atom), Side Arm (Beam), Comelz"


@pytest.mark.parametrize(
    "aneh",
    [
        (["Layer Cutt Machine"], -22, 0),
        (["Cutt", "Machine"], 0, 0),
        (["Cutt Mechine"], 0, 0),
        (["Machine"], 0, 0),
        (["Cutt Machine"], 0, -30),
        (["Cutt Machine"], 0, 45),
    ],
)
def test_pfc_label_mesin_tidak_rapi(tmp_path, aneh):
    """Satu kotak yang ditulis berbeda tetap terbaca, dan kotak lain tidak terganggu."""
    hasil = baca_pfc(contoh.pfc_gabung(tmp_path / "pfc.pdf", label="Cutt Machine", pemisah=". ", aneh=aneh))
    assert [dev for _, _, dev, _ in hasil] == DEV_GABUNG
    assert hasil[1][3] == "Traveling (Atom), Side Arm (Beam), Win Wings"


@pytest.mark.parametrize("geser", [0, 60])
@pytest.mark.parametrize(
    "judul",
    [{3: "7-3 Stripes"}, {3: "3-3 Stripes"}, {3: "3 Stripes"}, {3: " "}, {1: " "}, {4: " "}, {5: " "}],
)
def test_pfc_judul_kotak_tidak_terbaca(tmp_path, judul, geser):
    """Tabel mesin tidak boleh masuk ke kotak tetangganya."""
    hasil = baca_pfc(contoh.pfc_gabung(tmp_path / "pfc.pdf", geser, judul=judul))
    assert [dev for _, _, dev, _ in hasil] == DEV_GABUNG
    assert all(mesin.count("Traveling") == 1 for *_, mesin in hasil)


def test_pfc_judul_disingkat(tmp_path):
    """Judul dikenali dari namanya, walaupun judul di sebelahnya juga tidak terbaca."""
    judul = {2: " ", 3: "3-3 Stripes Lateral/Medial", 4: " "}
    hasil = baca_pfc(contoh.pfc_gabung(tmp_path / "pfc.pdf", judul=judul))
    assert [dev for _, _, dev, _ in hasil] == DEV_GABUNG


@pytest.mark.parametrize("judul", ["Lateral/Medial", "Lateral/Media"])
def test_pfc_singkatan(judul):
    assert _singkatan("3 Stripes Lat/Med", f"3 Stripes {judul}")
    assert not _singkatan("3 Stripes Lat", f"3 Stripes {judul}")
    assert not _singkatan("Quarter Lateral", "Quarter Medial")


@pytest.mark.parametrize(
    "opsi", [{}, dict(jarak=110), dict(putar=90), dict(putar=270), dict(nama_di_bawah=True)]
)
def test_pfc_kotak_tanpa_tabel_daftar(tmp_path, opsi):
    """COMELZ di baris Cutting Dies bukan mesin; yang dihitung hanya di bawah Cutt. Machine."""
    hasil = baca_pfc(contoh.pfc_kotak(tmp_path / "pfc.pdf", **opsi))
    dev = ["OKC", "Manual", "Laser", "OKC", "Manual"]
    assert hasil == [
        (" ".join(nama), pcs, d, ", ".join(mesin)) for (_, nama, pcs, mesin, _), d in zip(contoh.KOTAK, dev)
    ]


def test_pfc(berkas):
    assert [(nama, pcs, dev) for nama, pcs, dev, _ in baca_pfc(berkas["pfc"])] == [
        ("Toe Cap", 2, "Laser"),
        ("Quarter", 4, "OKC"),
        ("Lining", 2, "Manual"),
    ]


@pytest.fixture
def selesai(app, berkas):
    """Klien yang sudah menyelesaikan semua langkah sampai report dibuat."""
    k = Klien(app)
    for nama in ("lpd", "report", *"ACDEH"):
        assert "galat" not in k.unggah(berkas[nama])
    assert [x["model"] for x in k.lihat()["butuh"]] == [SAMBA, LEBAR]
    k.post(f"{API}/proses", status=400)

    token = k.kirim(f"{API}/pfc", berkas["pfc"])["token"]
    k.post(f"{API}/model", model=SAMBA, aksi="pfc", token=token)
    d = k.post(f"{API}/model", model=LEBAR, aksi="samakan", dari="RUNFALCON 6 M WIDE")
    assert {v["nama"]: v["saran"] for v in d["tanya"]} == {"MODEL ANEH": "", "Quater": "Quarter"}
    jawaban = [
        dict(
            jenis=v["jenis"],
            model=v["model"],
            nama=v["nama"],
            aksi="ok" if v["saran"] else "abaikan",
            padanan=[v["saran"]],
        )
        for v in d["tanya"]
    ]
    k.post(f"{API}/nama", jawaban=jawaban)
    k.post(f"{API}/proses")
    return k


def _tanda(ws, kolom):
    """{(model, komponen): 'OKC'/'Laser'/'Manual'} dari tiga kolom tanda."""
    out, komp = {}, []
    for n in range(6, ws.max_row + 1):
        if ws[f"C{n}"].value:
            isi = [w for k, w in zip(kolom, ("OKC", "Laser", "Manual")) if ws[f"{k}{n}"].value]
            komp.append((ws[f"C{n}"].value, "/".join(isi)))
        elif ws[f"B{n}"].value:
            out.update({(ws[f"B{n}"].value, nama): t for nama, t in komp})
            komp = []
    return out


def test_isi_report(selesai, berkas):
    wb = openpyxl.load_workbook(io.BytesIO(selesai.unduh("report")))
    asli = openpyxl.load_workbook(berkas["report"])
    assert wb.sheetnames == ["November", "Data Cutting", "Summary", "ALL Monthly"]
    ws, lama = wb["November"], asli["Oktober"]

    actual = _tanda(ws, "KLM")
    reguler = {k: v for (m, k), v in actual.items() if m == "RUNFALCON 6 M"}
    # Vamp: qty 1 di Comelz mengalahkan Laser. Tongue: Laser, tetapi tercantum di Gedung E.
    assert reguler == {"Vamp": "OKC", "Tongue": "OKC", "Heel Lat": "OKC", "Heel Med": "OKC"}
    # WIDE: Vamp hanya jalan di sheet tersembunyi, jadi Manual
    assert actual["RUNFALCON 6 M WIDE", "Vamp"] == "Manual"
    assert actual["RUNFALCON 6 M WIDE", "Tongue"] == "OKC"
    assert actual[SAMBA, "Toe Cap"] == "Laser"
    assert actual[SAMBA, "Quarter"] == "OKC"
    assert actual[SAMBA, "Lining"] == "Manual"
    assert actual["GAZELLE U", "Vamp"] == ""  # tidak ada di LPD

    # Dev dan IE model lama tidak berubah; model PFC: Dev dari PFC, IE kosong
    for kolom in ("EFG", "HIJ"):
        baru = _tanda(ws, kolom)
        assert {k: baru[k] for k in _tanda(lama, kolom)} == _tanda(lama, kolom)
    assert _tanda(ws, "EFG")[SAMBA, "Quarter"] == "OKC"
    assert _tanda(ws, "HIJ")[SAMBA, "Quarter"] == ""


def _komponen(k, model):
    return next(x for x in k.lihat()["selesai"] if x["model"] == model)["komp"]


def _ubah(k, model, komp, status=200, semula=None):
    semula = semula or [[c["nama"], c["pcs"], c["dev"] or ""] for c in _komponen(k, model)]
    return k.post(f"{API}/model", status, model=model, aksi="ubah", semula=semula, komp=komp)


def test_ubah_komponen_tersimpan(selesai):
    """Hapus, ubah, dan tambah komponen; IE tetap menempel di komponennya."""
    lama = _tanda(openpyxl.load_workbook(io.BytesIO(selesai.unduh("report")))["November"], "HIJ")
    komp = [dict(c, asal=i) for i, c in enumerate(_komponen(selesai, LEBAR))]
    dibuang = komp.pop(0)
    komp[0]["pcs"] = "4"
    komp.append(dict(nama="Tab", pcs=2, dev="Laser", asal=None))
    _ubah(selesai, LEBAR, komp)
    assert [(c["nama"], c["pcs"]) for c in _komponen(selesai, LEBAR)] == [(komp[0]["nama"], 4)] + [
        (c["nama"], c["pcs"]) for c in komp[1:]
    ]
    assert selesai.lihat()["hasil"]["usang"] is True

    selesai.post(f"{API}/proses")
    ws = openpyxl.load_workbook(io.BytesIO(selesai.unduh("report")))["November"]
    ie, dev = _tanda(ws, "HIJ"), _tanda(ws, "EFG")
    assert (LEBAR, dibuang["nama"]) not in dev
    assert dev[LEBAR, "Tab"] == "Laser" and ie[LEBAR, "Tab"] == ""
    assert any(lama[LEBAR, c["nama"]] for c in komp[:-1])
    for c in komp[:-1]:
        assert ie[LEBAR, c["nama"]] == lama[LEBAR, c["nama"]]


def test_ubah_komponen_ditolak(selesai):
    sah = [dict(c, asal=i) for i, c in enumerate(_komponen(selesai, SAMBA))]
    for salah in (
        dict(nama=" "),
        dict(pcs=0),
        dict(pcs="1.5"),
        dict(pcs=""),
        dict(dev="Robot"),
        dict(dev=""),
    ):
        _ubah(selesai, SAMBA, [dict(sah[0], **salah)], status=400)
    _ubah(selesai, SAMBA, [], status=400)
    _ubah(selesai, SAMBA, sah, status=400, semula=[["Lain", 2, "OKC"]])
    _ubah(selesai, "RUNFALCON 6 M", sah, status=400, semula=[["Vamp", 2, "OKC"]])
    assert _komponen(selesai, SAMBA) == [{k: c[k] for k in ("nama", "pcs", "dev")} for c in sah]


def test_komponen_pfc_disunting_sebelum_disimpan(app, berkas):
    k = Klien(app)
    k.unggah(berkas["lpd"])
    k.unggah(berkas["report"])
    r = k.kirim(f"{API}/pfc", berkas["pfc"])
    komp = [dict(c, asal=i) for i, c in enumerate(r["komp"])]
    k.post(f"{API}/model", model=SAMBA, aksi="pfc", token=r["token"], komp=komp)
    assert "diubah" not in k.lihat()["selesai"][0]["sumber"]
    k.post(f"{API}/model", model=SAMBA, aksi="batal")
    komp[2]["dev"] = "OKC"
    k.post(f"{API}/model", model=SAMBA, aksi="pfc", token=r["token"], komp=komp[1:], ikut=[LEBAR])
    for m in (SAMBA, LEBAR):
        assert [(c["nama"], c["dev"]) for c in _komponen(k, m)] == [("Quarter", "OKC"), ("Lining", "OKC")]
    assert all("diubah manual" in x["sumber"] for x in k.lihat()["selesai"])


def test_data_cutting(selesai):
    ws = openpyxl.load_workbook(io.BytesIO(selesai.unduh("report")))["Data Cutting"]
    qty = {ws[f"B{n}"].value: (ws[f"C{n}"].value, ws[f"H{n}"].value) for n in range(6, 12)}
    assert qty["RUNFALCON 6 M"] == (None, 1500)
    assert qty["RUNFALCON 6 M WIDE"] == (None, 300)
    assert qty["GAZELLE U"] == ("NOT RUNNING", None)
    assert qty[SAMBA] == (None, 200) and qty[LEBAR] == (None, 50)
    assert ws["B12"].value == "GRAND TOTAL" and ws["H12"].value == "=SUM(H6:H11)"


def test_nama_sheet_data_cutting_berakhiran(tmp_path):
    """Sheet "Data Cutting-UP" diterima, dan rujukan di Summary ikut bergeser."""
    path = contoh.report(tmp_path / "r.xlsx", nama_dc="Data Cutting-UP")
    assert baca_file(path)["jenis"] == "REPORT"
    R = Report(path)
    lpd = {"RUNFALCON 6 M": 10, "MODEL BARU M": 5}
    R.isi_lpd({"RUNFALCON 6 M": "RUNFALCON 6 M"}, lpd, {"RUNFALCON 6 M": "RUNFALCON 6 M"})
    R.hitung()
    R.simpan(tmp_path / "hasil.xlsx")
    sm = openpyxl.load_workbook(tmp_path / "hasil.xlsx")["Summary"]
    assert sm["D6"].value == "='Data Cutting-UP'!L12"
    assert sm["T17"].value == "='Data Cutting-UP'!B10"


def test_baca_ulang_menghapus_pesan_gagal_lama(app, berkas):
    k = Klien(app)
    k.unggah(berkas["report"])
    B = app.extensions["auto_cutting"].simpanan.bulan(BULAN)
    B.s["file"][0].update(jenis=None, galat="gagal")
    B.simpan()
    k.post(f"{API}/baca/{B.s['file'][0]['id']}")
    x = k.lihat()["file"][0]
    assert x["jenis"] == "REPORT" and x["galat"] is None


def _isi_folder(app):
    dasar = pathlib.Path(app.extensions["auto_cutting"].simpanan.bulan(BULAN).p("file"))
    return {p.relative_to(dasar).as_posix().rsplit("/", 1)[0]: p.read_bytes() for p in dasar.rglob("*.xlsx")}


def test_folder_file_dipisah(app, berkas, tmp_path):
    k = Klien(app)
    i = k.kirim(f"{API}/unggah", berkas["lpd"])["baru"][0]["id"]
    asli = pathlib.Path(berkas["lpd"]).read_bytes()
    assert _isi_folder(app) == {"belum_terbaca": asli}
    k.post(f"{API}/baca/{i}")
    assert _isi_folder(app) == {"sudah_terbaca": asli}
    rusak = tmp_path / "rusak.xlsx"
    rusak.write_bytes(b"bukan excel")
    assert "galat" in k.unggah(rusak)
    assert _isi_folder(app) == {"sudah_terbaca": asli, "belum_terbaca": b"bukan excel"}


def test_file_versi_lama_dipindah_saat_mulai(app, berkas):
    """File yang dulu disimpan langsung di file/ tetap terbaca, lalu dipindah tanpa mengubah hasil."""
    k = Klien(app)
    k.unggah(berkas["report"])
    s = app.extensions["auto_cutting"].simpanan
    B = s.bulan(BULAN)
    x = B.s["file"][0]
    lama = pathlib.Path(B.p("file", x["id"] + x["ext"]))
    pathlib.Path(B.path_asli(x)).rename(lama)
    waktu = lama.stat().st_mtime_ns
    assert pathlib.Path(B.path_asli(x)) == lama and k.lihat()["acuan"]
    buat_aplikasi(Konfigurasi(data_dir=s.dir, password="uji"))
    baru = pathlib.Path(B.path_asli(x))
    assert baru.parent.name == "sudah_terbaca" and not lama.exists()
    assert baru.stat().st_mtime_ns == waktu


def _simpan_ulang(asal, tujuan, ubah=None):
    """Tiru file yang disimpan ulang atau didekripsi: datanya sama, byte-nya berbeda."""
    wb = openpyxl.load_workbook(asal)
    wb.properties.title = "disimpan ulang"
    if ubah:
        ubah(wb.active)
    wb.save(tujuan)
    return tujuan


@pytest.mark.parametrize("jenis", ["A", "E", "lpd"])
def test_duplikat_tidak_disimpan(app, berkas, tmp_path, jenis):
    k = Klien(app)
    k.unggah(berkas[jenis])
    ulang = k.unggah(_simpan_ulang(berkas[jenis], tmp_path / "salinan.xlsx"))
    assert ulang["duplikat"]["dibuang"] == ["salinan.xlsx"]
    file = k.lihat()["file"]
    assert [x["nama"] for x in file] == [pathlib.Path(berkas[jenis]).name]
    assert len(_isi_folder(app)) == 1
    assert "duplikat" not in k.post(f"{API}/baca/{file[0]['id']}")
    assert len(k.lihat()["file"]) == 1


def test_nama_sama_data_beda_tetap_disimpan(app, berkas, tmp_path):
    k = Klien(app)
    k.unggah(berkas["A"])
    beda = _simpan_ulang(berkas["A"], tmp_path / "daily_A.xlsx", lambda ws: ws.cell(4, 4, 999))
    assert "duplikat" not in k.unggah(beda)
    assert [x["nama"] for x in k.lihat()["file"]] == ["daily_A.xlsx"] * 2


def test_file_terenkripsi_diganti_setelah_didekripsi(app, berkas, tmp_path):
    k = Klien(app)
    for nama in ("daily_A.xlsx", "lain.xlsx"):
        (tmp_path / nama).write_bytes(b"terenkripsi " + nama.encode())
        k.unggah(tmp_path / nama)
    assert k.unggah(berkas["A"])["diganti"] == ["daily_A.xlsx"]
    assert {(x["nama"], x["jenis"]) for x in k.lihat()["file"]} == {
        ("daily_A.xlsx", "A"),
        ("lain.xlsx", None),
    }


def test_pfc_sama_disimpan_sekali(app, berkas):
    k = Klien(app)
    token = {k.kirim(f"{API}/pfc", berkas["pfc"])["token"] for _ in range(2)}
    assert len(token) == 1
    folder = pathlib.Path(app.extensions["auto_cutting"].simpanan.bulan(BULAN).p("pfc"))
    assert len(list(folder.glob("*.pdf"))) == 1


def test_hapus_banyak(app, berkas, monkeypatch):
    k = Klien(app)
    for nama in ("lpd", "report", "A", "C"):
        k.unggah(berkas[nama])
    id_file = {x["nama"]: x["id"] for x in k.lihat()["file"]}
    d = k.post(f"{API}/hapus", id=[id_file["daily_A.xlsx"], id_file["lpd.xlsx"], "tidak-ada"])
    assert {x["nama"] for x in d["file"]} == {"report.xlsx", "daily_C.xlsx"}
    B = app.extensions["auto_cutting"].simpanan.bulan(BULAN)
    assert len(list(pathlib.Path(B.p("file")).rglob("*.xlsx"))) == 2
    assert len(list(pathlib.Path(B.p("baca")).iterdir())) == 2
    k.post(f"{API}/hapus", status=400, id="semua")

    # file yang sedang dipakai tetap tercatat, yang lain tetap terhapus
    hapus = os.remove

    def terkunci(path):
        if id_file["report.xlsx"] in str(path):
            raise PermissionError("sedang dipakai")
        hapus(path)

    monkeypatch.setattr(os, "remove", terkunci)
    assert "report.xlsx" in k.post(f"{API}/hapus", status=400, id=list(id_file.values()))["pesan"]
    assert [x["nama"] for x in k.lihat()["file"]] == ["report.xlsx"]


def test_report_asli_dan_grafik_utuh(app, selesai, berkas):
    asli = pathlib.Path(berkas["report"]).read_bytes()
    B = app.extensions["auto_cutting"].simpanan.bulan(BULAN)
    x = next(x for x in B.s["file"] if x["jenis"] == "REPORT")
    assert pathlib.Path(B.path_asli(x)).read_bytes() == asli

    lama, baru = (zipfile.ZipFile(io.BytesIO(b)) for b in (asli, selesai.unduh("report")))
    bagian = [n for n in lama.namelist() if "chart" in n or "drawing" in n or n.endswith("styles.xml")]
    assert len(bagian) >= 4
    for n in bagian:
        assert baru.read(n) == lama.read(n)


def test_hasil_ditandai_usang_kalau_input_berubah(app, selesai):
    assert selesai.lihat()["hasil"]["usang"] is False
    selesai.post("/api/kamus/hapus", id=selesai.c.get("/api/kamus").get_json()["nama"][0]["id"])
    assert selesai.lihat()["hasil"]["usang"] is True


def test_daily_asli_dihapus_datanya_tetap(app, selesai):
    s = app.extensions["auto_cutting"].simpanan
    sebelum = selesai.lihat()["jumlah_data"]
    assert bersihkan_daily(s, 0, dt.datetime(2099, 1, 1)) == 0
    assert bersihkan_daily(s, 30, dt.datetime(2026, 12, 15)) == 0
    assert bersihkan_daily(s, 30, dt.datetime(2099, 1, 1)) == 5
    assert selesai.lihat()["jumlah_data"] == sebelum
