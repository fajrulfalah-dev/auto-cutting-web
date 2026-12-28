"""Pengeditan sheet Excel langsung di XML, supaya format dan grafik tetap utuh."""

import re

from lxml import etree
from openpyxl.formula.translate import Translator

NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"

Q = "{%s}" % NS

RID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


def kol(ref: str) -> str:
    """Huruf kolom dari alamat sel: 'AB12' -> 'AB'."""
    return re.match(r"[A-Z]+", ref)[0]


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
