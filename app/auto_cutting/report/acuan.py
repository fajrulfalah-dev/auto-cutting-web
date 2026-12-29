"""Ringkasan report acuan."""

import collections

from .bulanan import KOLOM_IE, Report


class Acuan:
    """Ringkasan report acuan yang ringan, cukup untuk memetakan model dan komponen."""

    def __init__(self, d):
        self.blok = collections.OrderedDict(
            (b["nama"], dict(b, komp=[dict(c) for c in b["komp"]])) for b in d["blok"]
        )
        self.baris = collections.OrderedDict(d["baris"])
        self.ref = dict(d["ref"])
        self.dobel = d["dobel"]
        self.nama_bulan = d["nama_bulan"]

    def tambah_blok(self, nama, komp, ie=None):
        """Tambah blok model baru. Harus sejalan dengan Report.tambah_blok."""
        self.blok[nama] = dict(
            nama=nama,
            total=0,
            awal=0,
            baru=True,
            komp=[
                dict(baris=0, nama=a, pcs=b, dev=c, lama="", ie=ie[i] if ie else None)
                for i, (a, b, c) in enumerate(komp)
            ],
        )

    def isi_ie(self, nama, i, tanda):
        """Ganti IE komponen ke-i ("" = dikosongkan). Harus sejalan dengan Report.isi_ie."""
        self.blok[nama]["komp"][i]["ie"] = KOLOM_IE.get(tanda)

    def isi_dev(self, nama, i, tanda):
        """Isi Dev komponen ke-i yang masih kosong. Harus sejalan dengan Report.isi_dev."""
        self.blok[nama]["komp"][i]["dev"] = tanda

    def tambah_komponen(self, nama, komp, pcs, dev):
        """Tambah satu komponen di akhir blok. Harus sejalan dengan Report.tambah_komponen."""
        self.blok[nama]["komp"].append(dict(baris=0, nama=komp, pcs=pcs, dev=dev, lama="", ie=None))


def ringkas_report(path: str) -> dict:
    """Ringkasan report acuan yang bisa disimpan sebagai JSON (lihat Acuan)."""
    R = Report(path)
    for b in R.blok.values():
        for c in b["komp"]:
            c["ie"] = next((k for k in "HIJ" if R.bl.nilai(f'{k}{c["baris"]}')), None)
    return dict(
        blok=list(R.blok.values()),
        baris=list(R.baris.items()),
        ref=R.ref,
        dobel=R.dobel,
        nama_bulan=R.nama_bulan,
    )
