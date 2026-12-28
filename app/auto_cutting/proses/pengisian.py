"""Pengisian report bulanan dari hasil penyiapan."""

import os

from ..aturan import MESIN_OKC


def isi_report(S: dict, keluar: str) -> str:
    """Isi tanda Actual dan qty LPD, hitung rasio, lalu simpan report. Hasil: path file."""
    R = S["rep"]
    S["hasil"] = []
    for p in R.ganti_bulan(S["bulan"]):
        S["warn"].append(("Report", p, ""))
    aktif = {}
    for m, b in S["m2blok"].items():
        aktif.setdefault(b, []).append(m)
    for nm, b in R.blok.items():
        if nm not in aktif:
            R.isi_actual(nm, [None] * len(b["komp"]))
            continue
        tanda = []
        for i, c in enumerate(b["komp"]):
            t = S["tanda"][nm].get(i, [])
            okc = [x for x in t if x["mesin"] in MESIN_OKC]
            las = [x for x in t if x["mesin"] == "LASER"]
            a = "OKC" if okc else "Laser" if las else "Manual"
            tanda.append(a)
            for m in aktif[nm]:
                S["hasil"].append(
                    dict(
                        model=m,
                        blok=nm,
                        komp=c["nama"],
                        pcs=c["pcs"],
                        dev=c["dev"],
                        a=a,
                        mesin=", ".join(sorted({x["mesin"] for x in t})),
                        ged=", ".join(sorted({x["ged"] for x in t})),
                        tgl=", ".join(d.strftime("%d/%m") for d in sorted({x["tgl"] for x in t if x["tgl"]})),
                        qty=sum(x["qty"] or 0 for x in t) or None,
                        tanpa=any(x["qty"] is None for x in t),
                        sumber="; ".join(sorted({x["file"] for x in t})),
                        lama=c["lama"],
                    )
                )
        R.isi_actual(nm, tanda)
        if R.cek_rumus(nm):
            S["warn"].append(
                (
                    "Rumus diperbaiki",
                    f"Rumus baris total {nm} tidak mencakup komponennya dengan tepat, sudah dibetulkan di report hasil.",
                    f"Sheet {R.nama_bulan} baris {b['total']}",
                )
            )
    for m, n in R.dobel:
        S["warn"].append(
            (
                "Report",
                f"{m} tertulis dua kali di Data Cutting. Yang dipakai baris pertama, baris {n} ditandai NOT RUNNING.",
                "",
            )
        )
    S["hasil"].sort(key=lambda h: list(S["lpd"]).index(h["model"]))
    S["dc_baru"] = R.isi_lpd(S["m2dc"], S["lpd"], S["m2blok"])
    S["rasio"] = R.hitung()
    f = os.path.join(keluar, f'Report_Auto_Cutting_{S["bulan"]}.xlsx')
    R.simpan(f)
    return f
