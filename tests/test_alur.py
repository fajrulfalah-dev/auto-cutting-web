"""Alur lengkap lewat API: unggah, model baru, nama, report."""

import datetime as dt
import io
import json
import os
import pathlib
import zipfile

import openpyxl
import pytest
from lxml import etree

import contoh
from auto_cutting.konfigurasi import Konfigurasi
from auto_cutting.nama import kunci_abjad, posisi_abjad
from auto_cutting.pembaca import baca_file, baca_ie, baca_pfc
from auto_cutting.pembaca.pfc import _singkatan
from auto_cutting.pembersihan import bersihkan_daily
from auto_cutting.penyimpanan import Penyimpanan, baca_json, nama_bebas, tulis_json
from auto_cutting.proses import bandingkan_ie
from auto_cutting.report import Report
from auto_cutting.report.lembar_xml import geser_rumus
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


@pytest.mark.parametrize(
    "nomor, geser",
    [
        (["1", "2", "3", "4", "5", "6"], 0),
        (["1", "2", None, "4", "5", "6"], 0),
        (["1", "2", None, None, None, None], 0),
        (["1", "2", "1", "1", "1", "5"], 0),
        (["1", None, "3", "4", "5", "6"], 0),
        (["1", "2", "3 Quarter", "4", "5", "6"], 0),
        (["1", "2", "3", "4", "5", "6"], 6),
    ],
)
def test_pfc_nomor_tabel_tidak_urut(tmp_path, nomor, geser):
    """Satu nomor yang tidak terbaca tidak boleh membuang sisa tabelnya."""
    terlewat = []
    hasil = baca_pfc(contoh.pfc_nomor_kacau(tmp_path / "pfc.pdf", nomor, geser), terlewat)
    dev = ["OKC", "Manual", "OKC", "Laser", "Manual", "OKC"]
    harap = [(nama, pcs, d) for (nama, pcs, _), d in zip(contoh.TABEL, dev)] + [("Eyestay", 2, "OKC")]
    assert [x[:3] for x in hasil] == harap
    assert all(x[3].count("SideArm") == 1 for x in hasil)
    assert terlewat == []


def test_pfc_nomor_terlewat_diberitahukan(tmp_path, monkeypatch):
    monkeypatch.setattr(contoh, "TABEL", contoh.TABEL[:4])
    terlewat = []
    baca_pfc(contoh.pfc_nomor_kacau(tmp_path / "pfc.pdf", ["1", "2", "3", "4"]), terlewat)
    assert terlewat == [5, 6]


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


def _tanya_ulang(k, nama):
    """Hapus jawaban kamus supaya namanya ditanyakan lagi."""
    for r in k.c.get("/api/kamus").get_json()["nama"]:
        if r["nama"] == nama:
            k.post("/api/kamus/hapus", id=r["id"])
    return next(v for v in k.lihat()["tanya"] if v["nama"] == nama)


def _tambah(k, v, status=200, **komponen):
    j = {x: v[x] for x in ("jenis", "model", "nama")}
    return k.post(f"{API}/nama", status, jawaban=[dict(j, aksi="tambah", komponen=komponen)])


def test_tambah_komponen_model_baru(selesai):
    v = _tanya_ulang(selesai, "Quater")
    for salah in (dict(dev=""), dict(pcs=0), dict(nama=" "), dict(nama="quarter"), dict(nama="A; B")):
        _tambah(selesai, v, 400, **(dict(nama="Quarter RF", pcs=2, dev="Laser") | salah))
    d = _tambah(selesai, v, nama="Quarter RF", pcs="2", dev="Laser")
    assert d["tanya"] == []
    assert _komponen(selesai, SAMBA)[-1] == dict(nama="Quarter RF", pcs=2, dev="Laser")
    kamus = selesai.c.get("/api/kamus").get_json()
    assert kamus["tambahan"] == []
    assert [r["padanan"] for r in kamus["nama"] if r["nama"] == "Quater"] == ["Quarter RF"]


def test_lengkapi_komponen_dari_pfc(app, berkas, tmp_path):
    """Daftar di report acuan kurang lengkap: ditambah dari PFC, yang sudah ada tidak berubah."""
    k, blok = Klien(app), "RUNFALCON 6 M"
    baris = [(blok, "QUARTER", 5), (blok, "LINING KAIN", 5)]
    for f in (berkas["lpd"], berkas["report"], _daily_a(tmp_path / "d.xlsx", *baris)):
        k.unggah(f)
    for m in (SAMBA, LEBAR):
        k.post(f"{API}/model", model=m, aksi="lewati")
    quarter, lining = k.lihat()["tanya"]

    def cek(model, status=200):
        isi = io.BytesIO(pathlib.Path(berkas["pfc"]).read_bytes())
        data = dict(file=(isi, "pfc.pdf"), model=model, daily="QUARTER")
        r = k.c.post(f"{API}/pfc", headers=HEADER, data=data)
        assert r.status_code == status
        return {c["nama"]: c for c in r.get_json().get("komp", [])}

    cek("TIDAK ADA", 400)
    komp = cek(blok)
    assert [c["ada"] for c in komp.values()] == [None] * 3
    assert [n for n, c in komp.items() if c["cocok"]] == ["Quarter"]

    j = dict({x: quarter[x] for x in ("jenis", "model", "nama")}, aksi="lengkapi")
    kirim = [{x: komp[n][x] for x in ("nama", "pcs", "dev")} for n in ("Quarter", "Lining")]
    for salah in ([], "x", [kirim[0], dict(kirim[1], dev="")], [kirim[0]] * 2, [dict(kirim[0], nama="Vamp")]):
        k.post(f"{API}/nama", 400, jawaban=[dict(j, komponen=salah)])
    assert k.c.get("/api/kamus").get_json()["tambahan"] == []  # yang gagal tidak tersimpan sebagian
    d = k.post(f"{API}/nama", jawaban=[dict(j, komponen=kirim)])
    # Quarter cocok sendiri; yang lain tinggal dipilih dari daftar yang sudah lengkap
    assert [v["nama"] for v in d["tanya"]] == ["LINING KAIN"]
    assert d["tanya"][0]["daftar"] == ["Vamp", "Tongue", "Heel Lat", "Heel Med", "Quarter", "Lining"]
    assert {n: c["ada"] for n, c in cek(blok).items()} == {
        "Toe Cap": None,
        "Quarter": "Quarter",
        "Lining": "Lining",
    }
    k.post(f"{API}/nama", jawaban=[dict(lining, aksi="ok", padanan=["Lining"])])
    k.post(f"{API}/proses")
    ws = openpyxl.load_workbook(io.BytesIO(k.unduh("report")))["November"]
    dev, actual = _tanda(ws, "EFG"), _tanda(ws, "KLM")
    assert (dev[blok, "Quarter"], actual[blok, "Quarter"]) == ("OKC", "OKC")
    assert (dev[blok, "Vamp"], dev[blok, "Lining"], actual[blok, "Lining"]) == ("OKC", "Manual", "OKC")


@pytest.fixture
def ada_olay(app, berkas, tmp_path):
    """Daily memuat komponen yang belum terdaftar di model yang sudah ada di report acuan."""
    k = Klien(app)
    wb = openpyxl.load_workbook(berkas["report"])
    ws = wb["Oktober"]
    ws["V12"] = "=SUM(D6:D9)+D13+'Data Cutting'!H10+Summary!D5"
    ws.merge_cells("V13:W14")
    grafik = contoh.BarChart()
    grafik.add_data(contoh.Reference(ws, min_col=4, min_row=6, max_row=9))
    ws.add_chart(grafik, "X12")
    ws["D12"].comment = openpyxl.comments.Comment("catatan", "uji")
    wb.save(tmp_path / "report.xlsx")
    contoh._lengkapi_shared_strings(tmp_path / "report.xlsx")
    daily = openpyxl.Workbook()
    daily.active.title = "COM LAS 1"
    isi = [("RUNFALCON 6 M", "HEELCAP OLAY", 5), ("RUNFALCON 6 M", "HCO", 5)]
    contoh._tabel(daily.active, "DAILY COMELZ", dt.datetime(2026, 11, 2), isi)
    daily.save(tmp_path / "daily.xlsx")
    for f in (berkas["lpd"], tmp_path / "report.xlsx", tmp_path / "daily.xlsx"):
        assert "galat" not in k.unggah(f)
    for m in (SAMBA, LEBAR):
        k.post(f"{API}/model", model=m, aksi="lewati")
    return k


def test_tambah_komponen_model_di_report(ada_olay, tmp_path):
    k, blok = ada_olay, "RUNFALCON 6 M"
    olay, hco = k.lihat()["tanya"]
    d = _tambah(k, olay, nama="Heelcap Overlay", pcs=2, dev="Laser")
    assert [v["nama"] for v in d["tanya"]] == ["HCO"] and "Heelcap Overlay" in d["tanya"][0]["daftar"]
    assert k.c.get("/api/kamus").get_json()["nama"] == []  # cocok sendiri, tidak perlu kamus
    assert _tambah(k, hco, nama="Heel Counter", pcs=4, dev="OKC")["tanya"] == []
    k.post(f"{API}/proses")

    isi = k.unduh("report")
    ws = openpyxl.load_workbook(io.BytesIO(isi))["November"]
    assert [ws[f"C{n}"].value for n in range(6, 12)][-2:] == ["Heelcap Overlay", "Heel Counter"]
    assert [ws[f"B{n}"].value for n in (10, 11, 12, 15, 18)] == [
        5,
        6,
        blok,
        "RUNFALCON 6 M WIDE",
        "GAZELLE U",
    ]
    dev, ie, actual = (_tanda(ws, x) for x in ("EFG", "HIJ", "KLM"))
    assert (dev[blok, "Heelcap Overlay"], dev[blok, "Heel Counter"]) == ("Laser", "OKC")
    assert ie[blok, "Heelcap Overlay"] == "" and actual[blok, "Heelcap Overlay"] == "OKC"
    assert ws["D12"].value == "=SUM(D6:D11)" and "SUMPRODUCT" in ws["Q12"].value
    assert ws["D18"].value == "=SUM(D16:D17)" and ws["O18"].value == "=B18"
    # yang ada di bawah sisipan ikut turun dua baris
    assert ws["V14"].value == "=SUM(D6:D9)+D15+'Data Cutting'!H10+Summary!D5"
    assert {"B12:C12", "B15:C15", "B18:C18", "V15:W16"} == {str(r) for r in ws.merged_cells.ranges}
    assert ws._charts[0].anchor._from.row == 13
    assert ws["D14"].comment.text == "catatan"
    assert any(str(c.sqref) == "E6:M18" for c in ws.conditional_formatting)

    hasil = openpyxl.load_workbook(io.BytesIO(isi), data_only=True)
    assert [hasil["November"][f"{x}12"].value for x in "PQRS"] == [14, 10, 2, 6]
    dc = {r[1].value: r for r in hasil["Data Cutting"].iter_rows(min_row=6)}
    assert [c.value for c in dc[blok][3:7]] == [14, 10, 2, 6]
    rumus = openpyxl.load_workbook(io.BytesIO(isi))["Data Cutting"]
    assert rumus["D6"].value == "=November!P12" and rumus["D7"].value == "=November!P15"
    assert "Rumus diperbaiki" not in {w[0] for w in k.lihat()["hasil"]["warn"] if blok + " tidak" in w[1]}

    # hasil bulan ini jadi acuan bulan depan: komponennya sudah ada, tidak ditambah lagi
    (tmp_path / "hasil.xlsx").write_bytes(isi)
    assert [c["nama"] for c in Report(tmp_path / "hasil.xlsx").blok[blok]["komp"]][-1] == "Heel Counter"

    d = k.post("/api/kamus/hapus", model=blok, komponen="Heel Counter")
    assert [x["nama"] for x in d["tambahan"]] == ["Heelcap Overlay"]
    d = k.lihat()
    assert [v["nama"] for v in d["tanya"]] == ["HCO"] and d["hasil"]["usang"] is True


def _daily_a(path, *baris):
    wb = openpyxl.Workbook()
    wb.active.title = "COM LAS 1"
    contoh._tabel(wb.active, "DAILY COMELZ", dt.datetime(2026, 11, 2), baris)
    wb.save(path)
    return path


def test_kartu_nama_menyebut_model_daily(app, berkas, tmp_path):
    """Model yang memakai blok model lain: kartu menyebut model aslinya dan sebabnya."""
    k = Klien(app)
    baris = [("DURAMO 11 W", "Mudguard", 5), ("SEPATU X", "Welt", 5), ("RUNFALCON 6 M WIDE", "Zipper", 5)]
    for f in (berkas["lpd"], berkas["report"], _daily_a(tmp_path / "d.xlsx", *baris)):
        k.unggah(f)
    s = app.extensions["auto_cutting"].simpanan
    s.tambah_kamus([dict(jenis="MODEL DAILY", model="", nama="SEPATU X", padanan="RUNFALCON 6 M", ok="OK")])
    v = {x["nama"]: x for x in k.lihat()["tanya"]}
    assert (v["Mudguard"]["model"], v["Mudguard"]["model_daily"]) == ("RUNFALCON 6 M", "DURAMO 11 W")
    assert "Data Cutting" in v["Mudguard"]["sebab"]
    assert v["Welt"]["model_daily"] == "SEPATU X" and "Kamus nama" in v["Welt"]["sebab"]
    assert v["Zipper"]["sebab"] == ""


def test_jawaban_versi_model_tidak_saling_menimpa(app, berkas, tmp_path):
    """Daftar komponen versi reguler dan WIDE berbeda: tiap versi cukup dijawab sekali."""
    k = Klien(app)
    reguler, lebar = "RUNFALCON 6 M", "RUNFALCON 6 M WIDE"
    baris = [
        (lebar, "KUARTER", 5),
        (reguler, "VQ", 5),
        (lebar, "VQ", 5),
        (reguler, "LIDAH", 5),
        (lebar, "LIDAH", 5),
    ]
    for f in (berkas["lpd"], berkas["report"], _daily_a(tmp_path / "d.xlsx", *baris)):
        k.unggah(f)
    v = next(v for v in k.lihat()["tanya"] if v["nama"] == "KUARTER")
    _tambah(k, v, nama="Kuarter", pcs=2, dev="OKC")  # hanya ada di WIDE
    pilih = {("VQ", reguler): "Heel Lat", ("VQ", lebar): "Kuarter", ("LIDAH", reguler): "Tongue"}
    dijawab = []
    while tanya := k.lihat()["tanya"]:
        v = tanya[0]
        dijawab.append((v["nama"], v["model"]))
        assert len(dijawab) == len(set(dijawab)), "ditanyakan lagi"
        k.post(f"{API}/nama", jawaban=[dict(v, aksi="ok", padanan=[pilih[dijawab[-1]]])])
    # LIDAH: jawaban versi reguler langsung berlaku di WIDE karena komponennya sama
    assert sorted(dijawab) == sorted(pilih)
    for m in (SAMBA, LEBAR):
        k.post(f"{API}/model", model=m, aksi="lewati")
    k.post(f"{API}/proses")
    actual = _tanda(openpyxl.load_workbook(io.BytesIO(k.unduh("report")))["November"], "KLM")
    assert {x for x, t in actual.items() if t == "OKC"} == {
        (reguler, "Heel Lat"),
        (reguler, "Tongue"),
        (lebar, "Kuarter"),
        (lebar, "Tongue"),
    }


def test_tambah_komponen_padanan_model_lain_tetap(ada_olay):
    """Jawaban untuk versi model lain tidak boleh hilang."""
    v = next(v for v in ada_olay.lihat()["tanya"] if v["nama"] == "HCO")
    s = ada_olay.c.application.extensions["auto_cutting"].simpanan
    s.tambah_kamus([dict(jenis="KOMPONEN", model=LEBAR, nama="HCO", padanan="Lidah", ok="OK")])
    _tambah(ada_olay, v, nama="Heel Counter", pcs=2, dev="OKC")
    assert {r["model"]: r["padanan"] for r in s.kamus()} == {LEBAR: "Lidah", v["model"]: "Heel Counter"}


def test_tunda_dari_versi_lama_tetap_berlaku(app, ada_olay):
    B = app.extensions["auto_cutting"].simpanan.bulan(BULAN)
    B.s["tunda"] = ["KOMPONEN|RUNFALCON6|HCO|LM|0"]
    B.simpan()
    d = ada_olay.lihat()
    assert [v["nama"] for v in d["tunda"]] == ["HCO"]
    d = ada_olay.post(f"{API}/nama", jawaban=[dict(d["tunda"][0], aksi="ok", padanan=["Vamp"])])
    assert d["tunda"] == [] and "HCO" not in {v["nama"] for v in d["tanya"]}


def test_nama_komponen_bertitik_koma_tersimpan(app, ada_olay):
    s = app.extensions["auto_cutting"].simpanan
    s.simpan_tambahan({"RUNFALCON 6 M": [["Logo; Backer", 2, "OKC"]]})
    v = next(v for v in ada_olay.lihat()["tanya"] if v["nama"] == "HCO")
    d = ada_olay.post(f"{API}/nama", jawaban=[dict(v, aksi="ok", padanan=["Logo; Backer"])])
    assert "HCO" not in {v["nama"] for v in d["tanya"]}


@pytest.mark.parametrize(
    "rumus, hasil",
    [
        ("SUM(D6:D9)+$D$10", "SUM(D6:D9)+$D$11"),
        ("'Mei'!P10+Mei!P9+Juni!P10", "'Mei'!P11+Mei!P9+Juni!P10"),
        ('IF(A10="A10",LOG10(B12),0)', 'IF(A11="A10",LOG10(B13),0)'),
        ("[1]Mei!P10+Mei!A9:B12", "[1]Mei!P10+Mei!A9:B13"),
    ],
)
def test_geser_rumus(rumus, hasil):
    assert geser_rumus(rumus, 10, "Mei", True) == hasil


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
    return {p.relative_to(dasar).as_posix(): p.read_bytes() for p in dasar.rglob("*.xlsx")}


def test_folder_file_per_jenis(app, berkas, tmp_path):
    k = Klien(app)
    i = k.kirim(f"{API}/unggah", berkas["lpd"])["baru"][0]["id"]
    asli = {n: pathlib.Path(berkas[n]).read_bytes() for n in ("lpd", "report", *"ACDEH")}
    assert _isi_folder(app) == {"Belum terbaca/lpd.xlsx": asli["lpd"]}
    k.post(f"{API}/baca/{i}")
    assert _isi_folder(app) == {"LPD/lpd.xlsx": asli["lpd"]}
    for n in ("report", *"ACDEH"):
        k.unggah(berkas[n])
    rusak = tmp_path / "rusak.xlsx"
    rusak.write_bytes(b"bukan excel")
    assert "galat" in k.unggah(rusak)
    harap = {f"Daily/Gedung {g}/daily_{g}.xlsx": asli[g] for g in "ACDEH"}
    harap |= {"LPD/lpd.xlsx": asli["lpd"], "Report acuan/report.xlsx": asli["report"]}
    assert _isi_folder(app) == harap | {"Belum terbaca/rusak.xlsx": b"bukan excel"}


def test_nama_file_kembar_dan_terlarang(tmp_path):
    (tmp_path / "LPD.xlsx").touch()
    assert nama_bebas(str(tmp_path), "LPD.xlsx", ".xlsx") == "LPD (2).xlsx"
    assert nama_bebas(str(tmp_path), 'a:b?"c.xlsx', ".xlsx") == "a_b__c.xlsx"
    assert nama_bebas(str(tmp_path), "con.xlsx", ".xlsx") == "_con.xlsx"
    assert nama_bebas(str(tmp_path), ". ..xlsx", ".xlsx") == "file.xlsx"
    panjang = nama_bebas(str(tmp_path), "실적" * 200 + ".xlsx", ".xlsx")
    assert panjang.startswith("실적") and len(panjang.encode()) < 200


@pytest.mark.parametrize("folder", ["", "sudah_terbaca"])
def test_file_versi_lama_dirapikan_saat_mulai(app, selesai, berkas, folder):
    """File bernama acak dari versi lama dipindah ke susunan baru; hasil yang ada tidak jadi usang."""
    s = app.extensions["auto_cutting"].simpanan
    B = s.bulan(BULAN)
    harap = _isi_folder(app)
    waktu = {}
    for x in B.s["file"]:
        lama = pathlib.Path(B.p("file", folder, x["id"] + x["ext"]))
        lama.parent.mkdir(exist_ok=True)
        pathlib.Path(B.path_asli(x)).rename(lama)
        waktu[x["id"]] = lama.stat().st_mtime_ns
        del x["path"]
    B.simpan()
    pfc = pathlib.Path(B.p("pfc"))
    catatan = next(pfc.glob("*.json"))
    (pfc / "pfc.pdf").rename(catatan.with_suffix(".pdf"))
    d = json.loads(catatan.read_text(encoding="utf-8"))
    del d["pdf"]
    catatan.write_text(json.dumps(d), encoding="utf-8")
    assert selesai.lihat()["hasil"]["usang"] is False

    for _ in range(2):  # menyalakan ulang berkali-kali tidak mengubah apa pun lagi
        buat_aplikasi(Konfigurasi(data_dir=s.dir, password="uji"))
        assert _isi_folder(app) == harap
        assert [p.name for p in pfc.glob("*.pdf")] == ["pfc.pdf"]
    B = s.bulan(BULAN)
    assert {x["id"]: os.stat(B.path_asli(x)).st_mtime_ns for x in B.s["file"]} == waktu
    assert not os.path.exists(B.p("file", "sudah_terbaca"))
    assert selesai.lihat()["hasil"]["usang"] is False
    selesai.post(f"{API}/proses")


def test_nama_file_yang_hilang_tidak_dipakai_lagi(app, berkas, tmp_path):
    k = Klien(app)
    k.unggah(berkas["A"])
    B = app.extensions["auto_cutting"].simpanan.bulan(BULAN)
    os.remove(B.path_asli(B.s["file"][0]))  # dihapus manual dari folder
    k.unggah(_simpan_ulang(berkas["A"], tmp_path / "daily_A.xlsx", lambda ws: ws.cell(4, 4, 999)))
    assert list(_isi_folder(app)) == ["Daily/Gedung A/daily_A (2).xlsx"]


def test_file_sedang_dibuka_dipindah_belakangan(app, berkas, monkeypatch):
    k = Klien(app)

    def terkunci(asal, tujuan):
        if str(asal).endswith(".xlsx"):
            raise PermissionError("sedang dipakai")
        ganti(asal, tujuan)

    ganti = os.replace
    monkeypatch.setattr(os, "replace", terkunci)
    k.unggah(berkas["A"])
    assert list(_isi_folder(app)) == ["Belum terbaca/daily_A.xlsx"]
    monkeypatch.undo()
    app.extensions["auto_cutting"].simpanan.rapikan_file()
    assert list(_isi_folder(app)) == ["Daily/Gedung A/daily_A.xlsx"]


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
    # salinan di server terenkripsi: unggah ulang tetap terbaca
    next(folder.glob("*.pdf")).write_bytes(b"terenkripsi")
    assert k.kirim(f"{API}/pfc", berkas["pfc"])["token"] in token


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
    bagian = [n for n in lama.namelist() if "chart" in n or "drawing" in n or "theme" in n]
    assert len(bagian) >= 4
    for n in bagian:
        assert baru.read(n) == lama.read(n)
    # gaya lama utuh; hanya boleh ada tambahan di belakangnya
    gaya = [etree.fromstring(z.read("xl/styles.xml")) for z in (lama, baru)]
    for a, b in zip(*gaya, strict=True):
        assert [etree.tostring(x) for x in a] == [etree.tostring(x) for x in b][: len(a)]


def _hijau(path):
    ws = openpyxl.load_workbook(path)["Data Cutting"]
    sel = [c for r in ws.iter_rows(min_row=6) for c in r]
    return {ws[f"B{c.row}"].value for c in sel if c.fill.fgColor.rgb == contoh.HIJAU_MUDA.fgColor.rgb}


def _report_bulan(acuan, bulan, qty, tujuan):
    """Buat report dari acuan dengan model LPD `qty`, tanpa daily."""
    R = Report(acuan)
    R.ganti_bulan(bulan)
    R.isi_lpd({m: m for m in qty if m in R.baris}, qty, {})
    R.hitung()
    R.simpan(tujuan)
    return tujuan


def test_hijau_hanya_model_baru_bulan_ini(berkas, tmp_path):
    lama = {"RUNFALCON 6 M": 10, "DURAMO 11 W": 5}
    nov = _report_bulan(
        berkas["report"], "2026-11", {**lama, "BARU A": 1, "BARU B": 1}, tmp_path / "nov.xlsx"
    )
    assert _hijau(nov) == {"BARU A", "BARU B"}
    # acuan bulan yang sama (hasil yang disunting lalu diunggah lagi): masih model baru
    assert _hijau(_report_bulan(nov, "2026-11", {**lama, "BARU A": 1}, tmp_path / "u.xlsx")) == {"BARU A"}
    # bulan depan, BARU B tidak jalan
    des = _report_bulan(nov, "2026-12", {**lama, "BARU A": 1, "BARU C": 1}, tmp_path / "des.xlsx")
    assert _hijau(des) == {"BARU C"}
    ws = openpyxl.load_workbook(des)["Data Cutting"]
    merah = {r[1].value for r in ws.iter_rows(min_row=6) if r[1].fill.fgColor.rgb == "FFFF0000"}
    assert "BARU B" in merah and "BARU A" not in merah
    # sebulan tanpa model baru, bulan sesudahnya tetap bisa hijau
    jan = _report_bulan(des, "2027-01", lama, tmp_path / "jan.xlsx")
    assert _hijau(jan) == set()
    assert _hijau(_report_bulan(jan, "2027-02", {**lama, "BARU D": 1}, tmp_path / "feb.xlsx")) == {"BARU D"}


def test_hijau_sheet_bulan_hanya_model_baru(berkas, tmp_path):
    """Nama model bulan lalu di sheet bulan memakai gaya blok biasa, dan model baru tetap hijau."""
    wb = openpyxl.load_workbook(berkas["report"])
    ws = wb["Oktober"]
    (biasa,) = [c for c in ws["B"] if c.value == "GAZELLE U"]
    for k in "BC":
        ws[f"{k}{biasa.row}"].fill = contoh.PatternFill("solid", fgColor="FF333333")
        ws[f"{k}{biasa.row}"].font = contoh.Font(color="FFFFFFFF")
    (muda,) = [c for c in ws["B"] if c.value == "RUNFALCON 6 M WIDE"]
    muda.fill = contoh.HIJAU_MUDA
    wb.save(tmp_path / "okt.xlsx")
    contoh._lengkapi_shared_strings(tmp_path / "okt.xlsx")

    def buat(acuan, bulan, tambah, tujuan):
        """{nama model: warna isian} di sheet bulan report hasil."""
        R = Report(tmp_path / acuan)
        for m in tambah:
            R.tambah_blok(m, [("Vamp", 2, "OKC")])
        R.ganti_bulan(bulan)
        qty = {m: 5 for m in ("RUNFALCON 6 M", *tambah)}
        R.isi_lpd({m: m for m in qty if m in R.baris}, qty, {m: m for m in qty})
        R.hitung()
        R.simpan(tmp_path / tujuan)
        ws = openpyxl.load_workbook(tmp_path / tujuan)[R.nama_bulan]
        sel = [c for c in ws["B"] if c.row > 5 and isinstance(c.value, str)]
        return {c.value: (c.fill.fgColor.rgb, c.font.color.rgb if c.font.color else None) for c in sel}

    lama = dict.fromkeys(["RUNFALCON 6 M", "RUNFALCON 6 M WIDE", "GAZELLE U"], ("FF333333", "FFFFFFFF"))
    hijau = contoh.HIJAU.fgColor.rgb
    nov = buat("okt.xlsx", "2026-11", ["BARU A"], "nov.xlsx")
    assert nov.pop("BARU A")[0] in (hijau, contoh.HIJAU_MUDA.fgColor.rgb) and nov == lama
    # acuan bulan yang sama: masih model baru
    assert buat("nov.xlsx", "2026-11", [], "ulang.xlsx")["BARU A"][0] == hijau
    # sebulan tanpa model baru, bulan sesudahnya tetap bisa hijau
    lama["BARU A"] = lama["GAZELLE U"]
    assert buat("nov.xlsx", "2026-12", [], "des.xlsx") == lama
    jan = buat("des.xlsx", "2027-01", ["BARU B"], "jan.xlsx")
    assert jan.pop("BARU B")[0] == hijau and jan == lama


def test_posisi_abjad():
    urut = ["GRANDCOURT 2.0 W", "GRAND COURT 3.0 M", "RUN 6.0 W", "RUN 6.5 M", "RUN 10 M", "RUN EASE M"]
    assert sorted(urut, key=kunci_abjad) == urut
    assert posisi_abjad("GRAND COURT 2.5 M", urut) == 1
    assert posisi_abjad("RUN 6 EXTRA WIDE M", urut) == 2
    assert posisi_abjad("AAA", urut) == 0
    assert posisi_abjad("ZZZ", urut) == 6
    assert posisi_abjad("AAA", []) == 0
    # satu nama yang salah tempat tidak mengacaukan, dan baris kosong dilewati
    assert posisi_abjad("D", ["A", "Z", "B", None, "C", "E", "F"]) == 5


@pytest.mark.parametrize("nomor", [True, False])
def test_model_baru_sesuai_abjad(berkas, tmp_path, nomor):
    wb = openpyxl.load_workbook(berkas["report"])
    ws, dc = wb["Oktober"], wb["Data Cutting"]
    ws["V20"], ws["V21"] = "=SUM(P6:P17)", "catatan"
    if nomor:
        for i in range(4):
            dc[f"A{6 + i}"] = i + 1
    wb.save(tmp_path / "okt.xlsx")
    contoh._lengkapi_shared_strings(tmp_path / "okt.xlsx")

    R = Report(tmp_path / "okt.xlsx")
    lama, baru = list(R.blok), ["SAMBA M", "ADIOS M", "HOOPS W", "HOOPS M"]
    for m in baru:
        R.tambah_blok(m, [("Quarter", 4, "OKC"), ("Heel", 2, "Manual")])
    R.isi_ie("HOOPS M", 1, "Laser")
    R.ganti_bulan("2026-11")
    qty = {"RUNFALCON 6 M": 10, "DURAMO 11 W": 5, **dict.fromkeys(baru, 1)}
    blok = {"RUNFALCON 6 M": "RUNFALCON 6 M", **{m: m for m in baru}}
    R.isi_lpd({m: m for m in qty if m in R.baris}, qty, blok)
    R.hitung()
    R.simpan(tmp_path / "nov.xlsx")

    # urutan model lama tidak berubah: di report contoh, GAZELLE memang di bawah
    H = Report(tmp_path / "nov.xlsx")
    assert [m for m in H.blok if m in lama] == lama
    assert [m for m in H.blok if m in baru] == ["ADIOS M", "HOOPS M", "HOOPS W", "SAMBA M"]
    assert list(H.blok)[0] == "ADIOS M"
    urut = list(H.baris)
    assert [m for m in urut if m in baru] == ["ADIOS M", "HOOPS M", "HOOPS W", "SAMBA M"]
    assert urut[0] == "ADIOS M" and urut[-1] == "SAMBA M"
    assert all(H.ref[m] == m for m in baru) and H.ref["GAZELLE U"] == "GAZELLE U"

    ws = openpyxl.load_workbook(tmp_path / "nov.xlsx")
    dc, bl = ws["Data Cutting"], ws["November"]
    angka = openpyxl.load_workbook(tmp_path / "nov.xlsx", data_only=True)
    n = 6 + len(urut)
    assert dc[f"B{n}"].value == "GRAND TOTAL" and dc[f"H{n}"].value == f"=SUM(H6:H{n - 1})"
    assert dc["J6"].value.startswith(f"=SUMPRODUCT(E6:E{n - 1}")
    assert all(dc[f"L{i}"].value.lstrip("=+") == f"F{i}*H{i}" for i in range(6, n))
    assert [dc[f"A{i}"].value for i in range(6, n)] == (
        list(range(1, len(urut) + 1)) if nomor else [None] * len(urut)
    )
    assert {m: dc[f"H{i}"].value for i, m in enumerate(urut, 6) if dc[f"H{i}"].value} == qty
    assert _hijau(tmp_path / "nov.xlsx") == set(baru)
    # daftar model di Summary ikut urutan Data Cutting
    assert [angka["Summary"][f"T{13 + i}"].value for i in range(len(urut))] == urut
    # komponen dan tanda tetap di modelnya
    assert _tanda(bl, "EFG")["RUNFALCON 6 M", "Tongue"] == "Laser"
    assert _tanda(bl, "HIJ")["HOOPS M", "Heel"] == "Laser"
    jumlah = next(c for c in bl["V"] if c.value and str(c.value).startswith("=SUM"))
    assert jumlah.value == f"=SUM(P6:P{17 + 3 * 4})" and bl[f"V{jumlah.row + 1}"].value == "catatan"


def test_acuan_terenkripsi_di_server(app, selesai):
    """Salinan report acuan dienkripsi DRM setelah diunggah: pesannya jelas, bukan kesalahan server."""
    B = app.extensions["auto_cutting"].simpanan.bulan(BULAN)
    x = next(x for x in B.s["file"] if x["jenis"] == "REPORT")
    pathlib.Path(B.path_asli(x)).write_bytes(b"terenkripsi")
    pesan = selesai.post(f"{API}/proses", status=400)["pesan"]
    assert "report.xlsx" in pesan and "unggah lagi" in pesan


def test_report_hasil_sedang_dibuka(selesai, monkeypatch):
    def terkunci(self, path):
        raise PermissionError(13, "dipakai", path)

    monkeypatch.setattr(Report, "simpan", terkunci)
    assert "Tutup" in selesai.post(f"{API}/proses", status=400)["pesan"]


def test_tambah_komponen_ada_baris_kosong_sebelum_total(berkas, tmp_path):
    wb = openpyxl.load_workbook(berkas["report"])
    ws = wb["Oktober"]
    for n in (9, 8):  # kosongkan dua komponen terakhir, barisnya hilang dari XML
        for kolom in range(1, 23):
            ws._cells.pop((n, kolom), None)
    wb.save(tmp_path / "r.xlsx")
    contoh._lengkapi_shared_strings(tmp_path / "r.xlsx")
    R = Report(tmp_path / "r.xlsx")
    R.tambah_komponen("RUNFALCON 6 M", "Quarter", 2, "OKC")
    R.hitung()
    R.simpan(tmp_path / "h.xlsx")
    komp = Report(tmp_path / "h.xlsx").blok["RUNFALCON 6 M"]["komp"]
    assert [(c["nama"], c["dev"]) for c in komp] == [("Vamp", "OKC"), ("Tongue", "Laser"), ("Quarter", "OKC")]


def test_hasil_ditandai_usang_kalau_input_berubah(app, selesai):
    assert selesai.lihat()["hasil"]["usang"] is False
    selesai.post("/api/kamus/hapus", id=selesai.c.get("/api/kamus").get_json()["nama"][0]["id"])
    assert selesai.lihat()["hasil"]["usang"] is True


@pytest.mark.parametrize("tata", ["biasa", "lain"])
def test_baca_ie(tmp_path, tata):
    (v,) = baca_ie(contoh.ie(tmp_path / "ie.xlsx", tata))
    assert (v["sheet"], v["model"]) == ("Cutting", "RUNFALCON 6 M")
    assert [(b["nama"], b["tanda"]) for b in v["baris"]] == [
        ("Vamp", "OKC"),
        ("Heel L/M (1st Cut)", "OKC"),
        ("Tongue Up", "Manual"),
        ("Logo", "Laser"),
    ]
    assert v["lewati"] == ["Vamp (SKIVING)"]


def _banding(daftar, baris, simpanan=None, model="ABC U"):
    baris = [dict(nama=n, tanda=t) for n, t in baris]
    return {x["nama"]: (x["ie"], x["status"]) for x in bandingkan_ie(model, daftar, baris, simpanan or {})}


def test_cocokkan_nama_ie():
    baris = [
        ("Toe Cap & Collar O'lay L/M (1st Cut)", "OKC"),
        ("Recutting Toe Cap & Collar O'lay L/M", "Manual"),
        ("Cutting Insole", "Manual"),
        ("Tounge Lining", "Laser"),
        ("Quarter", "OKC"),
        ("Quarter", "Manual"),
    ]
    komp = ["Toe Cap (First Cut)", "Toe Cap (Re Cut)", "Collar Olay Lat/Med (Re Cut)", "Insole"]
    hasil = _banding([*komp, "Tongue Lining", "Quarter", "Zzz"], baris)
    assert hasil == {
        "Toe Cap (First Cut)": ([0], "sama"),
        "Toe Cap (Re Cut)": ([1], "sama"),
        "Collar Olay Lat/Med (Re Cut)": ([1], "sama"),
        "Insole": ([2], "sama"),
        "Tongue Lining": ([3], "sama"),
        "Quarter": ([4, 5], "mirip"),  # dua mesin berbeda, harus dicek
        "Zzz": ([], ""),
    }


def test_jawaban_ie_diingat():
    baris = [("Collar Up", "OKC"), ("Collar", "Manual")]
    simpanan = {
        "MODEL LAIN M": dict(sumber="", komp={"Collar": ["OKC", "Collar Up"], "Heel": ["OKC", "Collar Up"]})
    }
    # jawaban model lain tidak mengalahkan nama yang sama persis
    assert _banding(["Collar", "Heel"], baris, simpanan) == {"Collar": ([1], "sama"), "Heel": ([0], "ingat")}
    assert _banding(["Collar"], baris, simpanan, "MODEL LAIN W") == {"Collar": ([0], "ingat")}


def _ie(k, model):
    x = next(x for x in k.c.get(f"{API}/ie").get_json()["model"] if x["model"] == model)
    return {c["nama"]: c["ie"] for c in x["komp"]}


def test_isi_ie(app, selesai, berkas, tmp_path):
    k, model = selesai, "RUNFALCON 6 M"
    lama = _ie(k, model)
    assert lama == {"Vamp": "OKC", "Tongue": "Manual", "Heel Lat": "Manual", "Heel Med": "Manual"}
    kosong = k.lihat()["ie_kosong"]
    f = k.kirim(f"{API}/ie/baca", contoh.ie(tmp_path / "IE Runfalcon.xlsx"))
    kirim = dict(token=f["token"], varian=0)
    h = k.post(f"{API}/ie/cocok", **kirim)
    assert (h["model"], h["beda_model"]) == (model, False)
    assert {x["nama"]: (x["ie"], x["status"]) for x in h["komp"]} == {
        "Vamp": ([0], "sama"),
        "Tongue": ([2], "mirip"),
        "Heel Lat": ([1], "sama"),
        "Heel Med": ([1], "sama"),
    }
    assert not k.lihat()["hasil"]["usang"]  # belum disimpan, jadi belum ada yang berubah

    pilihan = [dict(nama="Vamp", tanda=""), dict(nama="Tongue", ie=3), dict(nama="Heel Lat", ie=1)]
    k.post(f"{API}/ie/simpan", **kirim, model=model, pilihan=pilihan)
    baru = {"Vamp": "", "Tongue": "Laser", "Heel Lat": "OKC", "Heel Med": "Manual"}
    assert _ie(k, model) == baru
    assert k.lihat()["hasil"]["usang"]

    # model dari PFC, yang tadinya tanpa IE
    assert k.post(f"{API}/ie/cocok", **kirim, model=SAMBA)["beda_model"]
    k.post(f"{API}/ie/simpan", **kirim, model=SAMBA, pilihan=[dict(nama="Quarter", tanda="OKC")])
    assert k.lihat()["ie_kosong"] == kosong - 1

    k.post(f"{API}/proses")
    wb = openpyxl.load_workbook(io.BytesIO(k.unduh("report")))
    ws, asli = wb["November"], openpyxl.load_workbook(berkas["report"])["Oktober"]
    ie = _tanda(ws, "HIJ")
    assert {n: ie[model, n] for n in baru} == baru
    assert ie[SAMBA, "Quarter"] == "OKC"
    sama = {x: v for x, v in _tanda(asli, "HIJ").items() if x[0] != model}
    assert {x: ie[x] for x in sama} == sama
    assert _tanda(ws, "EFG")[model, "Vamp"] == "OKC"  # Dev tidak ikut berubah
    vamp = next(n for n in range(6, ws.max_row) if ws[f"C{n}"].value == "Vamp")
    assert ws[f"I{vamp + 1}"].font.b and not ws[f"H{vamp}"].font.b
    angka = openpyxl.load_workbook(io.BytesIO(k.unduh("report")), data_only=True)["November"]
    assert [angka[f"{x}{vamp + 4}"].value for x in "HIJ"] == [1, 1, 1]

    # nama yang sudah dijawab tidak ditanyakan lagi
    lagi = {x["nama"]: x["status"] for x in k.post(f"{API}/ie/cocok", **kirim)["komp"]}
    assert lagi["Tongue"] == "ingat"
    k.post(f"{API}/ie/hapus", model=model)
    assert _ie(k, model) == lama


def test_isi_dev_kosong_dari_pfc(app, berkas, tmp_path):
    """Dev yang kosong di report acuan diisi dari PFC. Dev yang sudah ada tidak berubah."""
    model = "RUNFALCON 6 M"
    wb = openpyxl.load_workbook(berkas["report"])
    ws = wb["Oktober"]
    for n, nama in ((6, "Quarter Lining"), (7, "Toe Cap"), (8, "Quarter")):
        ws[f"C{n}"] = nama
    for x in ("E6", "F7"):
        ws[x] = None  # Quarter (baris 8) tetap Manual, walaupun di PFC OKC
    acuan = tmp_path / "acuan.xlsx"
    wb.save(acuan)
    contoh._lengkapi_shared_strings(acuan)

    k = Klien(app)
    for f in (berkas["lpd"], acuan):
        assert "galat" not in k.unggah(f)
    token = k.kirim(f"{API}/pfc", berkas["pfc"])["token"]
    for m in (SAMBA, LEBAR):
        k.post(f"{API}/model", model=m, aksi="pfc", token=token)

    def dev():
        x = next(x for x in k.c.get(f"{API}/ie").get_json()["model"] if x["model"] == model)
        return [c["dev"] for c in x["komp"]]

    assert dev() == ["", "", "Manual", "Manual"]
    assert k.lihat()["dev_kurang"] == 1
    kirim = dict(token=token, model=model)
    h = k.post(f"{API}/dev/cocok", **kirim)
    assert [(x["nama"], x["status"]) for x in h["komp"]] == [("Quarter Lining", "mirip"), ("Toe Cap", "sama")]
    assert h["baris"][h["komp"][1]["ie"][0]]["tanda"] == "Laser"
    k.post(f"{API}/dev/simpan", status=400, **kirim, pilihan=[dict(nama="Toe Cap", tanda="")])
    k.post(f"{API}/dev/cocok", status=400, token="../../dev", model=model)
    pilihan = [
        dict(nama="Quarter Lining", tanda="OKC"),
        dict(nama="Toe Cap", ie=h["komp"][1]["ie"][0]),
        dict(nama="Quarter", tanda="OKC"),
    ]
    k.post(f"{API}/dev/simpan", **kirim, pilihan=pilihan)
    assert dev() == ["OKC", "Laser", "Manual", "Manual"]
    assert k.lihat()["dev_kurang"] == 0
    k.post(f"{API}/dev/cocok", status=400, **kirim)  # sudah lengkap

    k.post(f"{API}/proses")
    isi = k.unduh("report")
    hasil = openpyxl.load_workbook(io.BytesIO(isi))["November"]
    tanda = _tanda(hasil, "EFG")
    assert [tanda[model, x] for x in ("Quarter Lining", "Toe Cap", "Quarter")] == ["OKC", "Laser", "Manual"]
    assert hasil["E6"].font.b and hasil["F7"].font.b
    angka = openpyxl.load_workbook(io.BytesIO(isi), data_only=True)["November"]
    assert [angka[f"{x}10"].value for x in "EFG"] == [1, 1, 2]
    k.post(f"{API}/dev/hapus", model=model)
    assert dev() == ["", "", "Manual", "Manual"]


def test_ie_ditolak(selesai, tmp_path):
    k = selesai
    f = k.kirim(f"{API}/ie/baca", contoh.ie(tmp_path / "ie.xlsx", model="TIDAK ADA U"))
    kirim = dict(token=f["token"], varian=0)
    assert k.post(f"{API}/ie/cocok", **kirim)["model"] is None
    ok = dict(nama="Vamp", ie=0)
    for ubah in (
        dict(model="GAZELLE U"),  # tidak jalan bulan ini
        dict(token="../../kamus"),
        dict(varian=5),
        dict(pilihan=[]),
        dict(pilihan=[dict(ok, ie=99)]),
        dict(pilihan=[dict(nama="Vamp", tanda="Robot")]),
    ):
        k.post(f"{API}/ie/simpan", status=400, **(dict(kirim, model=SAMBA, pilihan=[ok]) | ubah))
    # file IE di langkah File diarahkan ke halamannya, dan file lain ditolak di halaman IE
    assert "halaman Projection" in k.unggah(tmp_path / "ie.xlsx")["galat"]
    r = k.c.post(f"{API}/ie/baca", headers=HEADER, data={"file": (io.BytesIO(_xlsx_kosong()), "x.xlsx")})
    assert r.status_code == 400 and "MACHINE" in r.get_json()["pesan"]


def test_kamus_awal_hanya_untuk_server_baru(tmp_path):
    bawaan = pathlib.Path(contoh.__file__).parent.parent / "app" / "kamus_awal.json"
    s = Penyimpanan(str(tmp_path / "data"))
    assert s.isi_kamus_awal(str(tmp_path / "tidak ada.json")) == 0
    n = s.isi_kamus_awal(str(bawaan))
    assert n and len(s.kamus()) == n
    s.simpan_kamus([])  # sudah dihapus pengguna: jangan diisi lagi
    assert s.isi_kamus_awal(str(bawaan)) == 0 and s.kamus() == []


def test_json_terkunci_sebentar(tmp_path, monkeypatch):
    asli, gagal = os.replace, [1, 1]

    def terkunci(asal, tujuan):
        if gagal:
            gagal.pop()
            raise PermissionError
        asli(asal, tujuan)

    monkeypatch.setattr(os, "replace", terkunci)
    path = str(tmp_path / "x.json")
    tulis_json(path, [1])
    assert baca_json(path, None) == [1]
    assert os.listdir(tmp_path) == ["x.json"]


def _xlsx_kosong():
    isi = io.BytesIO()
    openpyxl.Workbook().save(isi)
    return isi.getvalue()


def test_daily_asli_dihapus_datanya_tetap(app, selesai):
    s = app.extensions["auto_cutting"].simpanan
    sebelum = selesai.lihat()["jumlah_data"]
    assert bersihkan_daily(s, 0, dt.datetime(2099, 1, 1)) == 0
    assert bersihkan_daily(s, 30, dt.datetime(2026, 12, 15)) == 0
    assert bersihkan_daily(s, 30, dt.datetime(2099, 1, 1)) == 5
    assert selesai.lihat()["jumlah_data"] == sebelum


@pytest.mark.parametrize("sudah_diringkas", [False, True])
def test_report_bulan_lalu_terenkripsi_tidak_menghalangi_bulan_baru(
    selesai, berkas, tmp_path, sudah_diringkas
):
    baru = "/api/bulan/2026-12"
    if sudah_diringkas:
        assert selesai.c.get(baru).get_json()["acuan"]
    hasil = next(tmp_path.rglob(f"Report_Auto_Cutting_{BULAN}.xlsx"))
    hasil.write_bytes(b"terenkripsi" * 500)
    r = selesai.c.get(baru)
    assert r.status_code == 200
    d = r.get_json()
    assert d["acuan"] is None and d["acuan_galat"] == BULAN and not d["siap"]
    # report yang sama diunggah sendiri: dipakai sebagai acuan, peringatannya hilang
    i = selesai.kirim(f"{baru}/unggah", berkas["report"])["baru"][0]["id"]
    selesai.post(f"{baru}/baca/{i}")
    d = selesai.c.get(baru).get_json()
    assert d["acuan"] and d["acuan_galat"] is None
