"""Penyiapan data satu bulan: saring daily, cek kelengkapan, petakan model dan nama."""

import calendar
import collections
import datetime as dt

from ..aturan import GEDUNG, PADANAN_BAWAAN
from ..nama import kunci, kunci_keluarga, padat, sama_model, teks
from .ie import pasang_dev, pasang_ie
from .pencocokan import cocokkan, petakan_lpd


def siapkan(
    bulan: str,
    lpd: dict[str, float],
    rep,
    daily: list[tuple[str, str, list[dict]]],
    kamus: list[dict],
    pustaka: dict[str, dict],
    lewati: list[str],
    tunda: list[str],
    tambahan: dict[str, list[list]],
    ie: dict[str, dict],
    dev: dict[str, dict],
) -> dict:
    """Siapkan semua data yang dibutuhkan tampilan dan pembuatan report.

    lpd: {model: qty}. rep: Acuan atau Report. daily: [(nama file, gedung, baris)].
    tambahan: {blok: [[komponen, pcs, dev]]} untuk blok yang sudah ada di report acuan.
    ie: {blok: {komp: {nama: [tanda, nama di file IE]}}} yang disimpan lewat halaman Projection.
    dev: bentuknya sama dengan ie, isinya dari PFC dan hanya untuk komponen yang Dev-nya kosong.
    Hasilnya kamus status S yang dilengkapi bertahap oleh fungsi-fungsi di bawah.
    Tanpa LPD atau report acuan, hanya bagian daily yang terisi.
    """
    S = dict(bulan=bulan, warn=[], lpd=lpd, rep=rep, mentah=[], data=[], berkas=[])
    _kumpulkan_daily(S, daily)
    _saring_baris(S)
    _cek_kelengkapan(S)
    if not lpd or rep is None:
        return S
    _susun_kamus(S, kamus)
    _tambah_komponen(S, tambahan)
    petakan_lpd(S)
    _pilah_model_baru(S, pustaka, lewati)
    pasang_ie(rep, ie)
    pasang_dev(rep, dev)
    _pilah_nama(S, tunda)
    return S


def _ingatkan(S: dict, kategori: str, isi: str, lokasi: str = "") -> None:
    S["warn"].append((kategori, isi, lokasi))


def _di_bulan(tgl: dt.date, bulan: str) -> bool:
    return tgl.strftime("%Y-%m") == bulan


def _kumpulkan_daily(S: dict, daily: list[tuple[str, str, list[dict]]]) -> None:
    """Gabungkan baris semua daily dan ingatkan kalau satu tanggal ada di beberapa file."""
    asal = collections.defaultdict(set)
    for nama_file, gedung, baris in daily:
        isi = [
            dict(x, ged=gedung, file=nama_file, tgl=dt.date.fromisoformat(x["tgl"]) if x["tgl"] else None)
            for x in baris
        ]
        S["mentah"] += isi
        tanggal = sorted({x["tgl"] for x in isi if x["tgl"]})
        for t in tanggal:
            asal[gedung, t].add(nama_file)
        S["berkas"].append(
            (
                nama_file,
                "Daily Gedung " + gedung,
                ", ".join(t.strftime("%d/%m/%Y") for t in tanggal),
                len(isi),
                sum(x["qty"] or 0 for x in isi if not x["hidden"]),
            )
        )
    for (gedung, t), nama_file in sorted(asal.items()):
        if len(nama_file) > 1 and _di_bulan(t, S["bulan"]):
            _ingatkan(
                S,
                "File",
                f"Gedung {gedung} tanggal {t:%d/%m/%Y} ada di {len(nama_file)} file: "
                f"{', '.join(sorted(nama_file))}. Tanda x tidak terpengaruh, "
                "tetapi qty di Cek Data terhitung ganda.",
            )


def _saring_baris(S: dict) -> None:
    """Ambil baris yang benar-benar jalan di bulan ini ke S['data']."""
    luar = collections.Counter()
    for x in S["mentah"]:
        lokasi = f'{x["file"]} | {x["sheet"]} baris {x["baris"]}'
        if x["hidden"]:
            if x["qty"]:
                _ingatkan(
                    S,
                    "Data tersembunyi",
                    f'{x["model"]} - {x["komp"]} ({x["mesin"]}) hasil {x["qty"]:g}, tidak dihitung.',
                    lokasi,
                )
            continue
        if x["qty_ada"] and not x["qty"]:
            if x.get("teks_h"):
                _ingatkan(
                    S,
                    "Hasil bukan angka",
                    f'{x["model"]} - {x["komp"]}: "{x["teks_h"]}", dianggap tidak jalan.',
                    lokasi,
                )
            continue
        if not x["model"]:
            _ingatkan(S, "Model kosong", f'{x["komp"]} hasil {x["qty"]:g}, tidak dihitung.', lokasi)
            continue
        if x["tgl"] is None:
            _ingatkan(
                S, "Tanggal", f'Tanggal tidak terbaca: {x["model"]} - {x["komp"]}. Tetap dihitung.', lokasi
            )
        elif not _di_bulan(x["tgl"], S["bulan"]):
            luar[(x["file"], x["tgl"])] += 1
            continue
        S["data"].append(x)
    for (nama_file, t), n in luar.items():
        _ingatkan(
            S, "Tanggal", f"{t:%d/%m/%Y} di luar bulan {S['bulan']}: {n} baris tidak dihitung.", nama_file
        )


def _cek_kelengkapan(S: dict) -> None:
    """Catat tanggal daily yang ada dan yang kurang per gedung (hari kerja Senin sampai Sabtu)."""
    tahun, bulan = map(int, S["bulan"].split("-"))
    ada = collections.defaultdict(set)
    for x in S["mentah"]:
        if x["tgl"] and _di_bulan(x["tgl"], S["bulan"]):
            ada[x["ged"]].add(x["tgl"].day)
    jumlah_hari = calendar.monthrange(tahun, bulan)[1]
    kerja = [d for d in range(1, jumlah_hari + 1) if dt.date(tahun, bulan, d).weekday() < 6]
    S["ada"] = ada
    S["hari"] = sorted(set(kerja) | {d for v in ada.values() for d in v})
    S["kurang"] = {}
    for gedung in GEDUNG:
        kurang = [d for d in kerja if d not in ada[gedung]]
        S["kurang"][gedung] = kurang
        if kurang:
            _ingatkan(
                S,
                "Kelengkapan",
                f"Gedung {gedung} belum ada daily tanggal {', '.join(map(str, kurang))}.",
            )


def _susun_kamus(S: dict, kamus: list[dict]) -> None:
    """S['P']: kunci -> daftar padanan. Isi kamus pengguna mengalahkan padanan bawaan."""
    padanan, asli = {}, collections.OrderedDict()
    for jenis, model, nama, isi in PADANAN_BAWAAN:
        padanan[kunci(jenis, model, nama)] = [teks(q) for q in isi.split(";")]
    for r in kamus:
        k = kunci(r["jenis"], r["model"], r["nama"])
        asli[k] = r
        padanan[k] = [teks(q) for q in r["padanan"].split(";") if teks(q)] if r["ok"] == "OK" else []
    S["P"], S["T"] = padanan, asli
    S["keluarga"] = collections.defaultdict(list)  # jawaban komponen dari semua versi satu model
    for k, isi in padanan.items():
        if k[0] == "KOMPONEN" and k[1] != "*":
            S["keluarga"][kunci_keluarga(k)].append(isi)


def _tambah_komponen(S: dict, tambahan: dict[str, list[list]]) -> None:
    """Tambahkan komponen dari pengguna ke blok report acuan, kecuali yang sudah tertulis di sana."""
    rep = S["rep"]
    for model, daftar in tambahan.items():
        blok = sama_model(model, rep.blok)
        if not blok:
            continue
        for nama, pcs, dev in daftar:
            if padat(nama) in {padat(c["nama"]) for c in rep.blok[blok]["komp"]}:
                continue
            rep.tambah_komponen(blok, nama, pcs, dev)
            _ingatkan(S, "Komponen ditambahkan", f"{nama} di {blok}: {pcs} pcs, Dev {dev}, IE kosong.")


def _pilah_model_baru(S: dict, pustaka: dict[str, dict], lewati: list[str]) -> None:
    """Pilah model tanpa blok komponen: sudah diisi (baru), dilewati, atau masih dibutuhkan (butuh)."""
    rep = S["rep"]
    S["baru"], S["butuh"], S["dilewati"] = [], [], []
    for m in list(S["perlu"]):
        if m in pustaka:
            isi = pustaka[m]
            rep.tambah_blok(m, [tuple(c) for c in isi["komp"]], isi.get("ie"))
            S["m2blok"][m] = m
            S["baru"].append(m)
        elif m in lewati:
            rujukan = rep.ref.get(S["m2dc"].get(m))
            S["dilewati"].append(m)
            if rujukan:
                S["m2blok"][m] = rujukan
                S["sebab"][m] = f"{m} dilewati di langkah Model baru, jadi sementara memakai blok {rujukan}."
                _ingatkan(
                    S,
                    "PFC belum ada",
                    f"{m} dilewati. Sementara tetap memakai blok {rujukan} seperti di report acuan.",
                )
            else:
                _ingatkan(
                    S,
                    "PFC belum ada",
                    f"{m} dilewati. Qty tercatat, tetapi belum ikut dihitung di rasio.",
                )
        else:
            S["butuh"].append(m)
    S["butuh"].sort(key=lambda m: -S["lpd"][m])


def _pilah_nama(S: dict, tunda: list[str]) -> None:
    """Pilah nama yang belum dikenal: perlu ditanyakan (tanya) atau ditunda pengguna (tunda)."""
    S["tanya"], S["tunda"] = [], []
    for k, v in cocokkan(S).items():
        # tunda dari versi aplikasi lama belum membedakan gender dan lebar
        if "|".join(k) in tunda or "|".join(kunci_keluarga(k)) in tunda:
            S["tunda"].append(v)
            _ingatkan(
                S,
                "Nama belum dikonfirmasi",
                f'{v["nama"]} {v["model"]}: tidak dihitung, komponennya bisa tertulis Manual.',
                v["contoh"],
            )
        else:
            S["tanya"].append(v)
    for m, contoh in S["tak_lpd"].items():
        _ingatkan(
            S, "Model tidak ada di LPD", f"{m} jalan di daily, tetapi tidak ada di LPD bulan ini.", contoh
        )
