"""Penyimpanan berbasis file: status per bulan, kamus nama, dan komponen model baru."""

import json
import logging
import os
import posixpath
import re
import threading
import time
import uuid
import zipfile
from collections.abc import Callable, Collection

from .aturan import GEDUNG
from .galat import TidakDitemukan
from .nama import kunci, kunci_keluarga
from .report import ringkas_report

log = logging.getLogger(__name__)
FOLDER_JENIS = {"LPD": "LPD", "REPORT": "Report acuan", "PADANAN": "Padanan nama"}  # daily: per gedung
FOLDER_LAMA = ("belum_terbaca", "sudah_terbaca")  # susunan versi lama
KOLOM_KAMUS = ("jenis", "model", "nama", "padanan", "ok", "contoh")


def baca_json(path: str, bawaan):
    """Isi file JSON, atau nilai bawaan kalau filenya belum ada."""
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return bawaan


def tulis_json(path: str, data) -> None:
    """Tulis JSON secara atomik: file sementara dulu, baru menggantikan yang lama."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    sementara = f"{path}.{uuid.uuid4().hex[:6]}.tmp"
    with open(sementara, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    for sisa in range(9, -1, -1):
        try:
            return os.replace(sementara, path)
        except PermissionError:  # di Windows, antivirus atau DRM bisa mengunci file sebentar
            if not sisa:
                os.remove(sementara)
                raise
            time.sleep(0.1)


def nama_bebas(folder: str, nama: str, ext: str, dipakai: Collection[str] = ()) -> str:
    """Nama file yang aman dan belum dipakai di folder. Yang kembar diberi nomor: "LPD (2).xlsx".

    dipakai: nama yang sudah tercatat (huruf kecil), walaupun filenya mungkin sudah tidak ada.
    """
    dasar = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", os.path.splitext(nama)[0])
    dasar = dasar.encode()[:150].decode(errors="ignore").strip(" .") or "file"
    if re.fullmatch(r"(?i)(con|prn|aux|nul|com\d|lpt\d)(\..*)?", dasar):  # nama terlarang di Windows
        dasar = "_" + dasar
    hasil, n = dasar + ext, 1
    while hasil.lower() in dipakai or os.path.exists(os.path.join(folder, hasil)):
        n += 1
        hasil = f"{dasar} ({n}){ext}"
    return hasil


def id_nama(r: dict) -> str:
    """Tanda pengenal satu nama di kamus, dipakai di API dan daftar tunda."""
    return "|".join(kunci(r["jenis"], r["model"], r["nama"]))


def id_tunda(r: dict) -> set[str]:
    """Semua bentuk id satu nama di daftar tunda, termasuk dari versi aplikasi lama."""
    return {id_nama(r), "|".join(kunci_keluarga(kunci(r["jenis"], r["model"], r["nama"])))}


class Bulan:
    """Status dan folder file satu bulan report (YYYY-MM)."""

    def __init__(self, data_dir: str, b: str):
        if not re.fullmatch(r"20\d{2}-(0[1-9]|1[0-2])", b):
            raise TidakDitemukan(b)
        self.b = b
        self.dir = os.path.join(data_dir, "bulan", b)
        self.f = os.path.join(self.dir, "status.json")
        self.s = baca_json(self.f, dict(file=[], lewati=[], tunda=[], hasil=None))

    def simpan(self) -> None:
        tulis_json(self.f, self.s)

    def p(self, *bagian: str) -> str:
        """Path di dalam folder bulan ini."""
        return os.path.join(self.dir, *bagian)

    def file(self, i: str) -> dict:
        """Catatan file dengan id tertentu."""
        x = next((x for x in self.s["file"] if x["id"] == i), None)
        if x is None:
            raise TidakDitemukan(i)
        return x

    def path_asli(self, x: dict) -> str:
        """Path file asli yang diunggah, di mana pun letaknya sekarang."""
        lama = x["id"] + x["ext"]  # versi lama: nama acak di file/ atau di subfoldernya
        calon = [self._path_file(x[k]) for k in ("path", "path_lama") if x.get(k)]
        calon += [self.p("file", *d, lama) for d in ((FOLDER_LAMA[0],), (FOLDER_LAMA[1],), ())]
        return next((p for p in calon if os.path.exists(p)), calon[0])

    def _path_file(self, relatif: str) -> str:
        return self.p("file", *relatif.split("/"))

    def siapkan_tempat(self, x: dict) -> str:
        """Tempat file sesuai jenisnya, memakai nama aslinya. Hasil: path relatif di file/ yang belum dipakai."""
        jenis = x.get("jenis")
        folder = f"Daily/Gedung {jenis}" if jenis in GEDUNG else FOLDER_JENIS.get(jenis, "Belum terbaca")
        os.makedirs(self._path_file(folder), exist_ok=True)
        tercatat = [posixpath.split(y["path"]) for y in self.s["file"] if y is not x and y.get("path")]
        dipakai = {nama.lower() for d, nama in tercatat if d == folder}
        return f'{folder}/{nama_bebas(self._path_file(folder), x["nama"], x["ext"], dipakai)}'

    def rapikan(self, x: dict) -> None:
        """Pindahkan file asli ke folder jenisnya dengan nama aslinya. Isinya tidak berubah."""
        asal = self.path_asli(x)
        if not os.path.exists(asal):
            return
        tujuan = self.siapkan_tempat(x)
        if x.get("path") and posixpath.dirname(x["path"]) == posixpath.dirname(tujuan):
            if asal == self._path_file(x["path"]):
                return
        # dicatat dulu, baru dipindah: kalau server mati di tengah jalan, filenya tetap bisa ditemukan
        semula = x.get("path")
        x["path_lama"] = posixpath.relpath(asal.replace("\\", "/"), self.p("file").replace("\\", "/"))
        x["path"] = tujuan
        self.simpan()
        try:
            os.replace(asal, self._path_file(tujuan))
        except OSError as e:  # sedang dipakai program lain; tetap terbaca dari tempat lama
            log.warning("File %s belum bisa dipindah: %s", x["id"], e)
            x["path"] = semula or x["path_lama"]
        x.pop("path_lama")
        self.simpan()

    def path_pfc(self, token: str, nama: str) -> str:
        """Path PDF PFC, memakai nama aslinya. PDF yang sama (token = md5) selalu memakai file yang sama."""
        os.makedirs(self.p("pfc"), exist_ok=True)
        pdf = baca_json(self.p("pfc", token + ".json"), {}).get("pdf")
        return self.p("pfc", pdf or nama_bebas(self.p("pfc"), nama, ".pdf"))

    def path_ie(self, token: str, nama: str) -> str:
        """Path Excel IE, dengan aturan yang sama seperti path_pfc."""
        os.makedirs(self.p("ie"), exist_ok=True)
        lama = baca_json(self.p("ie", token + ".json"), {}).get("file")
        return self.p("ie", lama or nama_bebas(self.p("ie"), nama, os.path.splitext(nama)[1].lower()))

    def rapikan_semua(self) -> None:
        """Rapikan semua file bulan ini, termasuk yang disimpan versi lama dengan nama acak."""
        for x in self.s["file"]:
            self.rapikan(x)
        for d in FOLDER_LAMA:
            try:
                os.rmdir(self.p("file", d))  # hanya berhasil kalau sudah kosong
            except OSError:
                pass
        if not os.path.isdir(self.p("pfc")):
            return
        for f in os.listdir(self.p("pfc")):
            token, ext = os.path.splitext(f)
            lama = self.p("pfc", token + ".pdf")
            if ext != ".json" or not re.fullmatch("[0-9a-f]{32}", token) or not os.path.exists(lama):
                continue
            d = baca_json(self.p("pfc", f), {})
            if d.get("pdf") or not d.get("nama"):
                continue
            pdf = nama_bebas(self.p("pfc"), d["nama"], ".pdf")
            os.replace(lama, self.p("pfc", pdf))
            tulis_json(self.p("pfc", f), dict(d, pdf=pdf))

    def path_baca(self, x: dict) -> str:
        """Path hasil baca file."""
        return self.p("baca", x["id"] + ".json")

    def isi(self, x: dict) -> dict | None:
        """Hasil baca file, atau None kalau belum dibaca."""
        return baca_json(self.path_baca(x), None)

    def batal_lewati(self, model: str) -> None:
        self.s["lewati"] = [x for x in self.s["lewati"] if x != model]


class Penyimpanan:
    """Semua data di folder data. Perubahan dilakukan bergantian di dalam `kunci`."""

    def __init__(self, data_dir: str):
        self.dir = data_dir
        self.kunci = threading.RLock()
        self._f_kamus = os.path.join(data_dir, "kamus.json")
        self._f_pustaka = os.path.join(data_dir, "model_baru.json")
        self._f_tambahan = os.path.join(data_dir, "komponen_tambahan.json")
        self._f_ie = os.path.join(data_dir, "ie.json")
        self._f_dev = os.path.join(data_dir, "dev.json")
        os.makedirs(os.path.join(data_dir, "bulan"), exist_ok=True)

    def rahasia(self, nama: str, buat: Callable[[], str]) -> str:
        """Isi file rahasia, dibuat sekali kalau belum ada. File yang sudah ada tidak pernah ditimpa."""
        path = os.path.join(self.dir, nama)
        if not os.path.exists(path):
            with open(path, "w", encoding="utf-8") as f:
                f.write(buat())
            try:
                os.chmod(path, 0o600)
            except OSError:
                pass
        with open(path, "rb") as f:
            isi = f.read()
        try:
            return isi.decode("utf-8").strip()
        except UnicodeDecodeError:
            log.warning("%s bukan file teks biasa. Isinya tetap dipakai apa adanya.", nama)
            return isi.decode("latin-1").strip()  # latin-1 menerima byte apa pun

    # ---------- bulan ----------
    def bulan(self, b: str) -> Bulan:
        return Bulan(self.dir, b)

    def semua_bulan(self) -> list[str]:
        """Bulan yang punya data, terbaru dulu."""
        isi = os.listdir(os.path.join(self.dir, "bulan"))
        return sorted((d for d in isi if re.fullmatch(r"20\d{2}-\d{2}", d)), reverse=True)

    def rapikan_file(self) -> None:
        """Pisahkan file unggahan semua bulan ke folder per jenis, dengan nama aslinya."""
        for b in self.semua_bulan():
            try:
                with self.kunci:
                    self.bulan(b).rapikan_semua()
            except (OSError, ValueError, LookupError):
                log.exception("File bulan %s gagal dirapikan.", b)

    def acuan(self, B: Bulan) -> tuple[str | None, dict | None, str | None]:
        """Report acuan: (path, ringkasan, keterangan).

        Dipakai yang diunggah di bulan ini, atau hasil terakhir dari bulan sebelumnya. Kalau hasil itu tidak
        bisa dibuka (misalnya terenkripsi): (None, None, bulannya), supaya pengguna diminta mengunggahnya.
        """
        unggahan = [x for x in B.s["file"] if x.get("jenis") == "REPORT"]
        if unggahan:
            x = unggahan[-1]
            return B.path_asli(x), B.isi(x)["acuan"], x["nama"]
        for b in self.semua_bulan():
            if b >= B.b:
                continue
            lalu = self.bulan(b)
            hasil = lalu.s.get("hasil")
            if not hasil:
                continue
            path = lalu.p("hasil", hasil["report"])
            if not os.path.exists(path):
                continue
            ringkasan = self._ringkasan_hasil(path, lalu.p("hasil", "acuan.json"))
            if ringkasan is None:
                return None, None, b
            return path, ringkasan, f'{hasil["report"]} (hasil bulan {b} di server)'
        return None, None, None

    @staticmethod
    def _ringkasan_hasil(path: str, simpanan: str) -> dict | None:
        """Ringkasan report hasil, disimpan supaya cukup dibaca sekali. None kalau report-nya tidak bisa dibuka."""
        # dicek walaupun ringkasannya sudah ada, karena report utuhnya tetap dibutuhkan saat membuat report
        if not zipfile.is_zipfile(path):
            log.warning("Report hasil %s bukan file Excel yang bisa dibuka. Mungkin terenkripsi.", path)
            return None
        try:
            if (ringkasan := baca_json(simpanan, None)) is not None:
                return ringkasan
        except (OSError, ValueError):
            log.warning("Ringkasan %s tidak terbaca, dibuat ulang.", simpanan)
        try:
            ringkasan = ringkas_report(path)
        except Exception:
            log.exception("Report hasil %s gagal dibaca.", path)
            return None
        try:
            tulis_json(simpanan, ringkasan)
        except OSError:
            log.warning("Ringkasan %s belum bisa disimpan.", simpanan)
        return ringkasan

    # ---------- kamus nama dan komponen model baru ----------
    def kamus(self) -> list[dict]:
        return baca_json(self._f_kamus, [])

    def isi_kamus_awal(self, path: str) -> int:
        """Isi kamus dari file bawaan kalau server ini belum punya kamus. Hasil: jumlah nama yang diisi."""
        with self.kunci:
            if os.path.exists(self._f_kamus) or not (isi := baca_json(path, [])):
                return 0
            return self.tambah_kamus(isi)

    def simpan_kamus(self, isi: list[dict]) -> None:
        tulis_json(self._f_kamus, isi)

    def tambah_kamus(self, baru: list[dict]) -> int:
        """Tambah atau ganti nama di kamus. Hasil: jumlah nama yang dikirim."""
        isi = {id_nama(r): r for r in self.kamus()}
        for r in baru:
            isi[id_nama(r)] = {k: r.get(k, "") for k in KOLOM_KAMUS}
        self.simpan_kamus(list(isi.values()))
        return len(baru)

    def pustaka(self) -> dict[str, dict]:
        """Komponen model baru yang diisi lewat aplikasi: {model: {komp, ie, sumber}}."""
        return baca_json(self._f_pustaka, {})

    def simpan_pustaka(self, isi: dict[str, dict]) -> None:
        tulis_json(self._f_pustaka, isi)

    def ie(self) -> dict[str, dict]:
        """Projection (IE) dari file IE: {blok: {sumber, komp: {nama: [tanda, nama di file IE]}}}."""
        return baca_json(self._f_ie, {})

    def simpan_ie(self, isi: dict[str, dict]) -> None:
        tulis_json(self._f_ie, isi)

    def dev(self) -> dict[str, dict]:
        """Projection (Dev) dari PFC untuk komponen yang Dev-nya kosong. Bentuknya sama dengan ie()."""
        return baca_json(self._f_dev, {})

    def simpan_dev(self, isi: dict[str, dict]) -> None:
        tulis_json(self._f_dev, isi)

    def tambahan(self) -> dict[str, list[list]]:
        """Komponen yang ditambahkan pengguna ke model yang sudah ada di report: {blok: [[nama, pcs, dev]]}."""
        return baca_json(self._f_tambahan, {})

    def simpan_tambahan(self, isi: dict[str, list[list]]) -> None:
        tulis_json(self._f_tambahan, isi)
