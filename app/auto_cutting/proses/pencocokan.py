"""Pencocokan LPD dan daily ke blok komponen di report."""

import collections

from ..nama import cocok_komp, cocok_model, kunci, kunci_m, kunci_n, sama_model, saran, urai_komp, urai_model


def petakan_lpd(S: dict) -> None:
    """Tiap model LPD -> baris di Data Cutting dan blok komponen di sheet bulan."""
    R, P = S["rep"], S["P"]
    S["m2dc"], S["m2blok"], S["perlu"] = {}, {}, []
    pakai = set()
    for m in S["lpd"]:
        al = P.get(kunci("MODEL LPD", "", m)) or [m]
        dc = sama_model(al[0], [x for x in R.baris if x not in pakai])
        if dc:
            S["m2dc"][m] = dc
            pakai.add(dc)
        b = sama_model(m, R.blok) or sama_model(al[0], R.blok)
        if not b and dc in R.ref and urai_model(m)[2] == {"REG"}:
            b = R.ref[dc]  # nama beda, blok sudah dirujuk report
        if b:
            S["m2blok"][m] = b
        else:
            S["perlu"].append(m)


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
            kn = kunci_n("KOMPONEN", x["komp"])
            p = next(
                (P[k] for k in (("KOMPONEN", kunci_m("KOMPONEN", b), kn), ("KOMPONEN", "*", kn)) if k in P),
                None,
            )
            i = (
                [q for q, c in enumerate(daftar) if c in p]
                if p
                else [] if p == [] else cocok_komp(x["komp"], daftar)
            )
            if p == []:
                continue
            if not i:
                t("KOMPONEN", b, x["komp"], daftar, saran(x["komp"], daftar, urai_komp), src)
                S["tak_cocok"][m].add(x["komp"])
                continue
            for q in i:
                S["tanda"][b][q].append(x)
                x["hasil"].append((m, daftar[q]))
    return tanya
