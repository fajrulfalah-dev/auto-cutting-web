"""Pencocokan LPD dan daily ke blok komponen di report."""

import collections

from ..nama import (
    cocok_komp,
    cocok_model,
    kunci,
    kunci_keluarga,
    sama_model,
    saran,
    teks,
    urai_komp,
    urai_model,
)


def petakan_lpd(S: dict) -> None:
    """Tiap model LPD -> baris di Data Cutting dan blok komponen di sheet bulan."""
    R, P = S["rep"], S["P"]
    S["m2dc"], S["m2blok"], S["perlu"] = {}, {}, []
    S["sebab"] = {}  # model yang memakai blok model lain -> penjelasannya
    pakai = set()
    for m in S["lpd"]:
        al = P.get(kunci("MODEL LPD", "", m)) or [m]
        dc = sama_model(al[0], [x for x in R.baris if x not in pakai])
        if dc:
            S["m2dc"][m] = dc
            pakai.add(dc)
        b = sama_model(m, R.blok)
        if not b:
            b = sama_model(al[0], R.blok)
            if b:
                S["sebab"][m] = f"Di Kamus nama, model LPD {m} diartikan sebagai {al[0]}."
        if not b and dc in R.ref and urai_model(m)[2] == {"REG"}:
            b = R.ref[dc]  # nama beda, blok sudah dirujuk report
            S["sebab"][m] = f"Di report acuan, baris {dc} di sheet Data Cutting merujuk ke blok {b}."
        if b:
            S["m2blok"][m] = b
        else:
            S["perlu"].append(m)


def cari_komponen(S: dict, blok: str, nama: str, daftar: list[str]) -> list[int] | None:
    """Indeks komponen blok yang dimaksud nama di daily. None = diabaikan pengguna, [] = belum dikenal.

    Urutannya: jawaban untuk model ini, jawaban versi lain (M, W, WIDE) kalau komponennya ada di sini,
    jawaban untuk semua model, lalu kemiripan nama.
    """

    def cocok(p: list[str]) -> list[int]:
        # nama komponen yang memuat titik koma ikut terpotong di kamus
        return [
            i for i, c in enumerate(daftar) if c in p or {teks(q) for q in c.split(";") if teks(q)} <= set(p)
        ]

    k = kunci("KOMPONEN", blok, nama)
    if k in S["P"]:
        return cocok(S["P"][k]) if S["P"][k] else None
    versi_lain = S["keluarga"].get(kunci_keluarga(k), [])
    for p in versi_lain:
        if i := cocok(p):
            return i
    if versi_lain and not any(versi_lain):
        return None
    umum = S["P"].get(kunci("KOMPONEN", "*", nama))
    if umum is not None:
        return cocok(umum) if umum else None
    return cocok_komp(nama, daftar)


def cocokkan(S: dict) -> dict[tuple, dict]:
    """Cocokkan daily ke model & komponen. Mengembalikan daftar nama yang belum dikenal."""
    R, P = S["rep"], S["P"]
    tanya = collections.OrderedDict()
    memo = {}
    S["tak_lpd"] = {}
    S["tak_cocok"] = collections.defaultdict(set)
    S["tanda"] = collections.defaultdict(lambda: collections.defaultdict(list))
    dikenal = list(R.blok) + list(R.baris)

    def t(j, m, n, d, s, c):
        tanya.setdefault(kunci(j, m, n), dict(jenis=j, model=m, nama=n, daftar=d, saran=s, contoh=c))

    for x in S["data"]:
        src = f'Gedung {x["ged"]} | {x["file"]} | {x["sheet"]} baris {x["baris"]}'
        nm = x["model"]
        if nm not in memo:
            k = kunci("MODEL DAILY", "", nm)
            if k in P:
                memo[nm] = [y for a in P[k] for y in [sama_model(a, S["lpd"])] if y]
            else:
                memo[nm] = cocok_model(nm, S["lpd"])
                if not memo[nm]:
                    d = set(cocok_model(nm, R.baris))
                    memo[nm] = [m for m, y in S["m2dc"].items() if y in d]
                if not memo[nm]:
                    if cocok_model(nm, dikenal):
                        S["tak_lpd"].setdefault(nm, src)
                    else:
                        t("MODEL DAILY", "", nm, list(S["lpd"]), saran(nm, list(S["lpd"]), urai_model), src)
            if k in P and P[k] and not memo[nm]:
                S["tak_lpd"].setdefault(nm, src)
        x["hasil"] = []
        for m in memo[nm]:
            b = S["m2blok"].get(m)
            if not b:
                S["tak_cocok"][m].add(x["komp"])
                continue
            daftar = [c["nama"] for c in R.blok[b]["komp"]]
            i = cari_komponen(S, b, x["komp"], daftar)
            if i is None:
                continue
            if not i:
                t("KOMPONEN", b, x["komp"], daftar, saran(x["komp"], daftar, urai_komp), src)
                v = tanya[kunci("KOMPONEN", b, x["komp"])]
                if "sebab" not in v:  # baris pertama saja, sama dengan contoh
                    k = kunci("MODEL DAILY", "", nm)
                    kamus = f"Di Kamus nama, {nm} diartikan sebagai {'; '.join(P[k])}." if k in P else ""
                    v.update(model_daily=nm, sebab=" ".join(filter(None, (kamus, S["sebab"].get(m)))))
                S["tak_cocok"][m].add(x["komp"])
                continue
            for q in i:
                S["tanda"][b][q].append(x)
                x["hasil"].append((m, daftar[q]))
    return tanya
