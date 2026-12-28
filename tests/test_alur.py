"""Alur lengkap lewat API: unggah, model baru, nama, report."""

import datetime as dt
import io
import pathlib
import zipfile

import openpyxl
import pytest

import contoh
from auto_cutting.konfigurasi import Konfigurasi
from auto_cutting.pembaca import baca_file, baca_pfc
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


def test_daily_e_tanpa_qty_dan_sheet_tersembunyi(berkas):
    baris = baca_file(berkas["E"])["baris"]
    comelz = [x for x in baris if x["mesin"] == "COMELZ"]
    laser = [x for x in baris if x["mesin"] == "LASER"]
    assert comelz and all(x["qty"] is None and not x["qty_ada"] for x in comelz)
    assert laser and all(x["hidden"] for x in laser)


@pytest.mark.parametrize("judul", ["Cutting Machine", "CUTTING MACHINE :", "Cutt. Machine"])
def test_pfc_judul_mesin(tmp_path, judul):
    hasil = baca_pfc(contoh.pfc(tmp_path / "pfc.pdf", judul))
    assert [dev for _, _, dev, _ in hasil] == ["Laser", "OKC", "Manual"]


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
