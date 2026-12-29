"""Pengeditan sheet Excel langsung di XML, supaya format dan grafik tetap utuh."""

import itertools
import re

from lxml import etree
from openpyxl.formula.translate import Translator

NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"

Q = "{%s}" % NS

RID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


def kol(ref: str) -> str:
    """Huruf kolom dari alamat sel: 'AB12' -> 'AB'."""
    return re.match(r"[A-Z]+", ref)[0]


# teks dalam kutip | (sheet!)sel(:sel)
POLA_RUJUKAN = re.compile(
    r"""("[^"]*")|(?<![\w.$])((?:'(?:[^']|'')+'|[\w.\[\]]+)!)?"""
    r"""(\$?[A-Z]{1,3}\$?)(\d+)(?::(\$?[A-Z]{1,3}\$?)(\d+))?(?![\w(!.])"""
)


def geser_rumus(rumus: str, mulai: int, sheet: str, di_sheet_itu: bool, jumlah: int = 1) -> str:
    """Sesuaikan rujukan ke `sheet` setelah `jumlah` baris disisipkan di baris `mulai`.

    di_sheet_itu: rumusnya berada di sheet itu sendiri, jadi rujukan tanpa nama sheet ikut digeser.
    """

    def ganti(m: re.Match) -> str:
        if m[1] is not None:
            return m[0]
        tujuan = m[2][:-1].strip("'") if m[2] else None
        if tujuan != sheet and not (tujuan is None and di_sheet_itu):
            return m[0]
        naik = lambda n: str(int(n) + jumlah * (int(n) >= mulai))
        return (m[2] or "") + m[3] + naik(m[4]) + (f":{m[5]}{naik(m[6])}" if m[5] else "")

    return POLA_RUJUKAN.sub(ganti, rumus)


def geser_rentang(
    rentang: str, mulai: int, perluas_satu_baris: bool, jumlah: int = 1, perluas: bool = True
) -> str:
    """Geser daftar rentang ("E6:M9 K12"). Rentang yang berakhir tepat di atas `mulai` ikut diperluas,
    kecuali perluas=False.
    """
    hasil = []
    for r in rentang.split():
        m = re.fullmatch(r"([A-Z]+)(\d+)(?::([A-Z]+)(\d+))?", r)
        if not m:
            hasil.append(r)
            continue
        a, z = int(m[2]), int(m[4] or m[2])
        if z >= mulai or (perluas and z == mulai - 1 and (perluas_satu_baris or a < z)):
            z += jumlah
        a += jumlah * (a >= mulai)
        hasil.append(f"{m[1]}{a}:{m[3] or m[1]}{z}" if m[3] or a != z else f"{m[1]}{a}")
    return " ".join(hasil)


def nkol(k: str) -> int:
    """Nomor kolom dari hurufnya: 'A' -> 1."""
    n = 0
    for c in k:
        n = n * 26 + ord(c) - 64
    return n


class Lembar:
    """Satu sheet report yang diedit langsung di XML-nya."""

    def __init__(self, buku, nama, path):
        self.b = buku
        self.nama = nama
        self.path = path
        self.x = etree.fromstring(
            buku.isi[path], etree.XMLParser(huge_tree=True, resolve_entities=False, no_network=True)
        )
        self.sd = self.x.find(Q + "sheetData")
        self.r = {int(r.get("r")): r for r in self.sd}
        self._buka_shared()

    def _buka_shared(self):
        """Ubah shared formula menjadi rumus biasa supaya tiap sel bisa diedit sendiri."""
        induk = {}
        for r in self.sd:
            for c in r:
                f = c.find(Q + "f")
                if f is None or f.get("t") != "shared":
                    continue
                if f.text:
                    induk[f.get("si")] = ("=" + f.text, c.get("r"))
                else:
                    t, asal = induk[f.get("si")]
                    f.text = Translator(t, origin=asal).translate_formula(c.get("r"))[1:]
                for a in ("t", "si", "ref"):
                    f.attrib.pop(a, None)

    def baris(self, n):
        """Elemen baris ke-n, dibuat kalau belum ada."""
        if n not in self.r:
            e = etree.Element(Q + "row", r=str(n))
            lebih = [k for k in self.r if k > n]
            if lebih:
                self.r[min(lebih)].addprevious(e)
            else:
                self.sd.append(e)
            self.r[n] = e
        return self.r[n]

    def sisipkan(self, n, jumlah=1, blok_baru=False):
        """Geser baris n dan seterusnya `jumlah` ke bawah, beserta semua rujukan di sheet ini.

        blok_baru: baris itu bukan lanjutan baris di atasnya, jadi format bersyarat di atasnya tidak diperluas.
        """
        for k in sorted((k for k in self.r if k >= n), reverse=True):
            e = self.r.pop(k)
            e.set("r", str(k + jumlah))
            self.r[k + jumlah] = e
            for c in e:
                c.set("r", kol(c.get("r")) + str(k + jumlah))
        if blok_baru:
            sqref = lambda s: geser_rentang(s, n, False, jumlah, False)
        else:
            sqref = lambda s: geser_rentang(s, n, True, jumlah)
        # di dalam sheetData hanya rumus yang memuat rujukan, jadi sel lain dilewati supaya cepat
        luar = (e for anak in self.x if anak is not self.sd for e in anak.iter(etree.Element))
        for e in itertools.chain(self.sd.iter(Q + "f"), luar):
            jenis = etree.QName(e).localname
            if jenis in ("f", "formula", "formula1", "formula2") and e.text:
                e.text = geser_rumus(e.text, n, self.nama, True, jumlah)
            elif jenis == "sqref" and e.text:
                e.text = sqref(e.text)
            for a in ("ref", "sqref"):
                if e.get(a) and jenis not in ("dimension", "selection"):
                    e.set(a, sqref(e.get(a)) if a == "sqref" else geser_rentang(e.get(a), n, False, jumlah))
            if jenis == "brk" and e.getparent().tag == Q + "rowBreaks" and int(e.get("id")) >= n:
                e.set("id", str(int(e.get("id")) + jumlah))

    def sel(self, ref, buat=False):
        """Elemen sel. Kalau belum ada: None, atau dibuat jika buat=True."""
        n = int(re.search(r"\d+", ref)[0])
        if n not in self.r and not buat:
            return None
        row = self.baris(n)
        k = nkol(kol(ref))
        for c in row:
            q = nkol(kol(c.get("r")))
            if q == k:
                return c
            if q > k:
                if not buat:
                    return None
                e = etree.Element(Q + "c", r=ref)
                c.addprevious(e)
                return e
        if not buat:
            return None
        e = etree.SubElement(row, Q + "c", r=ref)
        return e

    def nilai(self, ref):
        """Nilai sel (hasil rumus kalau berisi rumus)."""
        c = self.sel(ref)
        if c is None:
            return None
        v = c.find(Q + "v")
        t = c.get("t")
        if t == "inlineStr":
            return "".join(c.itertext())
        if v is None or v.text is None:
            return None
        if t == "s":
            return self.b.ss[int(v.text)]
        if t in ("str", "e"):
            return v.text
        return float(v.text)

    def rumus(self, ref):
        """Rumus sel tanpa tanda '=', atau None."""
        c = self.sel(ref)
        f = c.find(Q + "f") if c is not None else None
        return f.text if f is not None else None

    def gaya(self, ref):
        """Indeks gaya (format) sel, atau None."""
        c = self.sel(ref)
        return c.get("s") if c is not None else None

    def set(self, ref, v=None, f=None, s=None):
        """Isi sel. v = nilai (juga dipakai sebagai hasil rumus), f = rumus, s = gaya."""
        c = self.sel(ref, True)
        for e in list(c):
            c.remove(e)
        c.attrib.pop("t", None)
        if s is not None:
            c.set("s", s)
        if f is not None:
            etree.SubElement(c, Q + "f").text = f
        if v is None or v == "":
            return
        e = etree.SubElement(c, Q + "v")
        if isinstance(v, str):
            if v.startswith("#"):
                c.set("t", "e")
                e.text = v
            elif f is not None:
                c.set("t", "str")
                e.text = v
            else:
                c.set("t", "s")
                e.text = str(self.b.teks_baru(v))
        else:
            e.text = repr(int(v)) if float(v).is_integer() else repr(float(v))

    def hasil(self, ref, v):  # perbarui hasil hitungan tanpa mengubah rumus
        """Perbarui hasil hitungan tanpa mengubah rumusnya."""
        f = self.rumus(ref)
        if f is not None:
            self.set(ref, v, f, self.gaya(ref))

    def bytes(self):
        """Isi sheet sebagai XML siap simpan."""
        return etree.tostring(self.x, xml_declaration=True, encoding="UTF-8", standalone=True)
