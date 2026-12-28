"""Report bulanan: baca, isi, hitung, dan simpan."""

import collections
import re
import zipfile

from lxml import etree

from ..nama import kosong, sheet_data_cutting, teks
from .lembar_xml import RID, Lembar, Q, kol, nkol

NAMA_BULAN = [
    "Januari",
    "Februari",
    "Maret",
    "April",
    "Mei",
    "Juni",
    "Juli",
    "Agustus",
    "September",
    "Oktober",
    "November",
    "Desember",
]

BULAN_EN = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]

SINGKAT = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


class Report:
    """Report bulanan: blok komponen, Data Cutting, Summary, dan ALL Monthly."""

    def __init__(self, path):
        with zipfile.ZipFile(path) as z:
            self.urut = z.namelist()
            self.isi = {n: z.read(n) for n in self.urut}
        self.wb = etree.fromstring(self.isi["xl/workbook.xml"])
        rel = {r.get("Id"): r.get("Target") for r in etree.fromstring(self.isi["xl/_rels/workbook.xml.rels"])}
        self.path = {
            s.get("name"): "xl/" + rel[s.get(RID)].replace("/xl/", "") for s in self.wb.find(Q + "sheets")
        }
        self.ssx = etree.fromstring(self.isi["xl/sharedStrings.xml"])
        self.ss = ["".join(t.text or "" for t in si.iter(Q + "t")) for si in self.ssx]
        self.ssi = {}
        st = etree.fromstring(self.isi["xl/styles.xml"])
        isi = []
        for f in st.find(Q + "fills"):
            g = f.find(".//" + Q + "fgColor")
            isi.append(g.get("rgb") if g is not None and g.get("rgb") else "")
        self.warna = [isi[int(x.get("fillId", 0))] for x in st.find(Q + "cellXfs")]
        nama_dc = sheet_data_cutting(self.path)
        if nama_dc is None:
            raise ValueError("Report bulanan harus punya sheet Data Cutting.")
        self.dc = Lembar(self, nama_dc, self.path[nama_dc])
        self.rujuk_dc = f"'{nama_dc}'!"  # awalan rujukan di rumus sheet lain
        self.sm = Lembar(self, "Summary", self.path["Summary"]) if "Summary" in self.path else None
        self.am = (
            Lembar(self, "ALL Monthly", self.path["ALL Monthly"]) if "ALL Monthly" in self.path else None
        )
        rujuk = collections.Counter(
            m
            for r in self.dc.x.iter(Q + "f")
            for m in re.findall(r"^'?([^'!]+)'?!\$?[PQRS]\$?\d+$", r.text or "")
        )
        self.nama_bulan = rujuk.most_common(1)[0][0]
        self.bl = Lembar(self, self.nama_bulan, self.path[self.nama_bulan])
        self._baca()

    def teks_baru(self, v):
        """Indeks teks di sharedStrings, ditambahkan kalau belum ada."""
        if v not in self.ssi:
            si = etree.SubElement(self.ssx, Q + "si")
            t = etree.SubElement(si, Q + "t")
            t.text = v
            t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            self.ss.append(v)
            self.ssi[v] = len(self.ss) - 1
        return self.ssi[v]

    def warna_sel(self, L, ref):
        """Warna isian sel (ARGB), atau teks kosong."""
        s = L.gaya(ref)
        return self.warna[int(s)] if s else ""

    def _baca(self):
        """Baca blok model di sheet bulan dan baris model di Data Cutting."""
        L = self.bl
        self.blok = collections.OrderedDict()
        komp = []
        self.ujung = 5
        for n in sorted(L.r):
            if n < 6:
                continue
            c = L.nilai(f"C{n}")
            b = L.nilai(f"B{n}")
            if not kosong(c):
                x = [L.nilai(f"{k}{n}") for k in "DEFGKLM"]
                komp.append(
                    dict(
                        baris=n,
                        nama=teks(c),
                        pcs=x[0] or 0,
                        dev="OKC" if x[1] else "Laser" if x[2] else "Manual" if x[3] else "",
                        lama="OKC" if x[4] else "Laser" if x[5] else "Manual" if x[6] else "",
                    )
                )
            elif komp and isinstance(b, str) and not kosong(b):
                nm = teks(b)
                if nm in self.blok:
                    nm += f" (baris {n})"
                self.blok[nm] = dict(nama=nm, total=n, awal=komp[0]["baris"], komp=komp)
                komp = []
                self.ujung = n
        D = self.dc
        self.baris = collections.OrderedDict()
        self.dobel = []
        aw = None
        for n in sorted(D.r):
            b = D.nilai(f"B{n}")
            if teks(b).upper() == "MODEL NAME":
                aw = n + 2
                continue
            if aw is None or n < aw:
                continue
            if teks(b).upper().startswith("GRAND TOTAL"):
                self.gt = n
                break
            if kosong(b):
                continue
            if teks(b) in self.baris:
                self.dobel.append((teks(b), n))
            else:
                self.baris[teks(b)] = n
        self.aw = aw
        t2n = {v["total"]: k for k, v in self.blok.items()}
        self.ref = {}
        for m, n in self.baris.items():
            f = re.search(r"!\$?P\$?(\d+)$", D.rumus(f"D{n}") or "")
            if f and int(f[1]) in t2n:
                self.ref[m] = t2n[int(f[1])]

    # ---------- menulis ----------
    def tambah_blok(self, nama, komp, ie=None):
        """komp: [(nama, pcs, dev)]. Ditaruh paling bawah sheet bulan supaya baris lama tidak bergeser."""
        L = self.bl
        acuan = next(
            (
                b
                for b in self.blok.values()
                if self.warna_sel(L, f'B{b["total"]}') == "FF00B050" and b["awal"] < b["total"]
            ),
            next(reversed(self.blok.values())),
        )
        ka, kt = L.r[acuan["awal"]], L.r[acuan["total"]]
        sx = next(
            (L.gaya(f'{k}{acuan["awal"]}') for k in "EFGHIJKLM" if L.nilai(f'{k}{acuan["awal"]}')), None
        )
        so = next(
            (L.gaya(f'{k}{acuan["awal"]}') for k in "EFGHIJKLM" if not L.nilai(f'{k}{acuan["awal"]}')), None
        )
        mulai = self.ujung + 1
        akhir = mulai + len(komp) - 1
        tot = akhir + 1

        def tiru(asal, n):
            if n in L.r:
                L.sd.remove(L.r.pop(n))
            e = L.baris(n)
            for a, v in asal.attrib.items():
                if a != "r":
                    e.set(a, v)
            for c in asal:
                if nkol(kol(c.get("r"))) <= 21:
                    q = etree.SubElement(e, Q + "c", r=kol(c.get("r")) + str(n))
                    if c.get("s"):
                        q.set("s", c.get("s"))

        daftar = []
        for i, (nm, pcs, dev) in enumerate(komp):
            n = mulai + i
            tiru(ka, n)
            L.set(f"B{n}", i + 1, s=L.gaya(f"B{n}"))
            L.set(f"C{n}", nm, s=L.gaya(f"C{n}"))
            L.set(f"D{n}", pcs, s=L.gaya(f"D{n}"))
            for k in "EFGHIJKLM":
                L.set(f"{k}{n}", s=so)
            if dev:
                L.set({"OKC": "E", "Laser": "F", "Manual": "G"}[dev] + str(n), "X", s=sx)
            if ie and ie[i]:
                L.set(ie[i] + str(n), "X", s=sx)
            daftar.append(dict(baris=n, nama=nm, pcs=pcs, dev=dev, lama=""))
        tiru(kt, tot)
        L.set(f"B{tot}", nama, s=L.gaya(f"B{tot}"))
        L.set(f"O{tot}", nama, f"B{tot}", L.gaya(f"O{tot}"))
        mc = L.x.find(Q + "mergeCells")
        etree.SubElement(mc, Q + "mergeCell", ref=f"B{tot}:C{tot}")
        mc.set("count", str(len(mc)))
        self.blok[nama] = dict(nama=nama, total=tot, awal=mulai, komp=daftar, baru=True)
        self.ujung = tot
        self._rumus_total(nama)
        cf = L.x.find(Q + "conditionalFormatting")  # warna kotak x sama seperti blok lain
        dxf = cf.find(Q + "cfRule").get("dxfId") if cf is not None else None
        if dxf:
            pr = max(int(r.get("priority")) for r in L.x.iter(Q + "cfRule")) + 1
            e = etree.Element(Q + "conditionalFormatting", sqref=f"E{mulai}:M{tot}")
            r = etree.SubElement(
                e,
                Q + "cfRule",
                type="containsText",
                dxfId=dxf,
                priority=str(pr),
                operator="containsText",
                text="x",
            )
            etree.SubElement(r, Q + "formula").text = f'NOT(ISERROR(SEARCH("x",E{mulai})))'
            cf.addprevious(e)

    def _rumus_total(self, nama):
        """Tulis ulang rumus baris total satu blok."""
        b = self.blok[nama]
        L = self.bl
        t, a, z = b["total"], b["awal"], b["total"] - 1
        L.set(f"D{t}", 0, f"SUM(D{a}:D{z})", L.gaya(f"D{t}"))
        for k in "EFGHIJKLM":
            L.set(f"{k}{t}", 0, f"SUBTOTAL(3,{k}{a}:{k}{z})", L.gaya(f"{k}{t}"))
        L.set(f"P{t}", 0, f"D{t}", L.gaya(f"P{t}"))
        dua = all(c["pcs"] == 2 for c in b["komp"])
        for k, p, q in (("Q", "E", "F"), ("R", "H", "I"), ("S", "K", "L")):
            if b.get("baru") and not dua:
                f = f'SUMPRODUCT(({p}{a}:{q}{z}<>"")*D{a}:D{z})'
            else:
                f = f"SUM({p}{t}:{q}{t})*2"
            L.set(f"{k}{t}", 0, f, L.gaya(f"{k}{t}"))
        L.set(
            f"T{t}", 0, f"S{t}/D{t}" if b.get("baru") and not dua else f"(K{t}+L{t})*2/D{t}", L.gaya(f"T{t}")
        )

    def cek_rumus(self, nama):
        """Rumus total yang rentangnya tidak pas dengan bloknya diperbaiki. True jika ada perbaikan."""
        b = self.blok[nama]
        t, a, z = b["total"], b["awal"], b["total"] - 1
        for k in "DEFGHIJKLM":
            f = (self.bl.rumus(f"{k}{t}") or "").replace("$", "")
            if not re.search(rf"\b{k}{a}:{k}{z}\b", f):
                self._rumus_total(nama)
                return True
        return False

    def isi_actual(self, nama, tanda):
        """tanda: list 'OKC'/'Laser'/'Manual'/None per komponen."""
        L = self.bl
        for c, a in zip(self.blok[nama]["komp"], tanda):
            n = c["baris"]
            g = [L.gaya(f"{k}{n}") for k in "KLM"]
            sx = next((L.gaya(f"{k}{n}") for k in "KLMGEFHIJ" if L.nilai(f"{k}{n}")), None)
            so = next((L.gaya(f"{k}{n}") for k in "KLM" if not L.nilai(f"{k}{n}")), None)
            for k, w, s in zip("KLM", ("OKC", "Laser", "Manual"), g):
                if a == w:
                    L.set(f"{k}{n}", "x", s=sx or s)
                elif L.nilai(f"{k}{n}"):
                    L.set(f"{k}{n}", s=so or s)

    def isi_lpd(self, lpd2baris, qty, m2blok):
        """lpd2baris: {model LPD: nama baris Data Cutting}. Model tanpa baris ditambahkan (hijau)."""
        D = self.dc
        aw = self.aw
        baru = [m for m in qty if m not in lpd2baris]
        n0 = len(baru)
        gt = self.gt
        cari = lambda w, q: next(
            (r for r in self.baris.values() if self.warna_sel(D, f"B{r}") == w and q(r)), None
        )
        merah = cari("FFFF0000", lambda r: D.nilai(f"C{r}"))
        hijau = cari("FF92D050", lambda r: D.nilai(f"H{r}"))
        biasa = next(
            (
                r
                for r in self.baris.values()
                if D.nilai(f"H{r}") and self.warna_sel(D, f"B{r}") not in ("FFFF0000", "FF92D050")
            ),
            None,
        )
        merah, hijau, biasa = [x or aw for x in (merah, hijau, biasa)]
        if n0:
            self._geser(gt, n0)
        gaya = {r: {k: D.gaya(f"{k}{r}") for k in "ABCDEFGHJLNP"} for r in (merah, hijau, biasa)}

        def pakai(n, r, kolom="BCDEFGH"):
            for k in kolom:
                if gaya[r].get(k):
                    D.sel(f"{k}{n}", True).set("s", gaya[r][k])

        def rujuk(n, m):
            b = m2blok.get(m)
            for k, p in zip("DEFG", "PQRS"):
                if b:
                    D.set(f"{k}{n}", 0, f"{self.nama_bulan}!{p}{self.blok[b]['total']}", D.gaya(f"{k}{n}"))
                else:
                    D.set(f"{k}{n}", s=D.gaya(f"{k}{n}"))

        jalan = {b: m for m, b in lpd2baris.items()}
        for b, n in list(self.baris.items()) + [(None, n) for _, n in self.dobel]:
            if b in jalan:
                if self.warna_sel(D, f"B{n}") == "FFFF0000" or D.nilai(f"C{n}"):
                    pakai(n, biasa)
                D.set(f"C{n}", s=D.gaya(f"C{n}"))
                rujuk(n, jalan[b])
                D.set(f"H{n}", qty[jalan[b]], s=D.gaya(f"H{n}"))
            else:
                pakai(n, merah)
                D.set(f"C{n}", "NOT RUNNING", s=D.gaya(f"C{n}"))
                D.set(f"H{n}", s=D.gaya(f"H{n}"))
        for i, m in enumerate(baru):
            n = gt + i
            D.baris(n)
            for k in "ABCDEFGHJLNP":
                if gaya[hijau].get(k):
                    D.sel(f"{k}{n}", True).set("s", gaya[hijau][k])
            D.set(f"B{n}", m, s=D.gaya(f"B{n}"))
            rujuk(n, m)
            D.set(f"H{n}", qty[m], s=D.gaya(f"H{n}"))
            for k, p in (("L", "F"), ("N", "G"), ("P", "D")):
                D.set(f"{k}{n}", 0, f"+{p}{n}*H{n}", D.gaya(f"{k}{n}"))
        self.gt = gt + n0
        return baru

    def _geser(self, gt, n):
        """Sisipkan n baris sebelum GRAND TOTAL di Data Cutting dan sesuaikan semua rujukannya."""
        D = self.dc
        for r in sorted((k for k in D.r if k >= gt), reverse=True):
            e = D.r.pop(r)
            e.set("r", str(r + n))
            D.r[r + n] = e
            for c in e:
                c.set("r", kol(c.get("r")) + str(r + n))
        naik = lambda s, awalan="": re.sub(
            awalan + r"(\$?[A-Z]{1,3}\$?)(\d+)\b",
            lambda m: m[0][: m.start(1) - m.start()] + m[1] + str(int(m[2]) + (n if int(m[2]) >= gt else 0)),
            s,
        )
        for f in D.x.iter(Q + "f"):
            if not f.text or "!" in f.text:
                continue
            f.text = re.sub(
                rf"(\$?([A-Z]+)\$?{self.aw}:\$?\2\$?){gt - 1}\b",
                rf"\g<1>{gt - 1 + n}",
                naik(f.text, r"(?<![A-Za-z#])"),
            )
        for t in ("autoFilter", "dimension"):
            e = D.x.find(Q + t)
            if e is not None:
                e.set("ref", naik(e.get("ref")))
        for d in self.wb.iter(Q + "definedName"):
            if d.text and self.rujuk_dc in d.text:
                d.text = ":".join(
                    naik(p) if i else naik(p, r"(?<=!)") for i, p in enumerate(d.text.split(":"))
                )
        if self.sm is not None:
            S = self.sm
            for f in S.x.iter(Q + "f"):
                if f.text and self.rujuk_dc in f.text:
                    f.text = naik(f.text, r"(?<=!)")
            ada = [
                int(re.search(r"\d+", c.get("r"))[0])
                for r in S.sd
                for c in r
                if kol(c.get("r")) == "T" and c.find(Q + "f") is not None
            ]
            if ada:  # daftar Model - Remark di Summary ikut bertambah
                z = max(ada)
                g1, g2 = S.gaya(f"T{z}"), S.gaya(f"U{z}")
                u = S.rumus(f"U{z + 1}")
                gu = S.gaya(f"U{z + 1}")
                if u:
                    S.set(f"U{z + 1}")
                for i in range(n):
                    S.set(f"T{z + 1 + i}", "", f"{self.rujuk_dc}B{gt + i}", g1)
                    S.set(f"U{z + 1 + i}", 0, f"{self.rujuk_dc}C{gt + i}", g2)
                if u:
                    S.set(f"U{z + 1 + n}", 0, u, gu)
                for c in S.x.iter(Q + "conditionalFormatting"):
                    c.set("sqref", re.sub(rf"U{z + 1}\b", f"U{z + 1 + n}", c.get("sqref")))

    def ganti_bulan(self, bulan):
        """Pakai report bulan lalu sebagai acuan bulan baru: ganti nama sheet, label, dan kolom ALL Monthly."""
        th, bl = int(bulan[:4]), int(bulan[5:]) - 1
        lama = self.nama_bulan
        baru = NAMA_BULAN[bl]
        pesan = []
        kini = [i for i in range(12) if lama.strip().lower() in (NAMA_BULAN[i].lower(), BULAN_EN[i].lower())]
        beda = not kini or kini[0] != bl
        if beda:
            if baru in self.path:
                raise SystemExit(f"Sheet {baru} sudah ada di report acuan.")
            for s in self.wb.find(Q + "sheets"):
                if s.get("name") == lama:
                    s.set("name", baru)
            for d in self.wb.iter(Q + "definedName"):
                if d.text:
                    d.text = re.sub(rf"'?{re.escape(lama)}'?!", baru + "!", d.text)
            for L in (self.dc, self.sm, self.am):
                if L is None:
                    continue
                for f in L.x.iter(Q + "f"):
                    if f.text:
                        f.text = re.sub(rf"'?{re.escape(lama)}'?!", baru + "!", f.text)
            self.nama_bulan = baru
            h = self.aw - 1
            self.dc.set(f"C{h}", BULAN_EN[bl], s=self.dc.gaya(f"C{h}"))
            for k in "JLNP":
                self.dc.set(f"{k}{h}", SINGKAT[bl], s=self.dc.gaya(f"{k}{h}"))
            if self.sm is not None:
                self.sm.set("D4", SINGKAT[bl], s=self.sm.gaya("D4"))
                self.sm.set("T12", f"Reduce Cutpiece On {BULAN_EN[bl]}-{str(th)[2:]}", s=self.sm.gaya("T12"))
            pesan.append(f"Report acuan bulan {lama} diubah menjadi {baru}.")
        self.am_kol = "CDEFGHIJKLMN"[bl]
        if self.am is not None:
            for k in "CDEFGHIJKLMN":
                for r in (4, 5, 6):
                    f = self.am.rumus(f"{k}{r}")
                    if k != self.am_kol and f and f.startswith("Summary!"):
                        if beda:
                            self.am.set(
                                f"{k}{r}", self.am.nilai(f"{k}{r}"), s=self.am.gaya(f"{k}{r}")
                            )  # bekukan angka bulan lalu
                        else:
                            pesan.append(
                                f"ALL Monthly {k}{r} ({self.am.nilai(f'{k}3')}) memakai rumus bulan berjalan, jadi angkanya ikut berubah. Sebaiknya diisi angka tetap."
                            )
            for r in (4, 5, 6):
                self.am.set(f"{self.am_kol}{r}", 0, f"Summary!D{r + 1}", self.am.gaya(f"{self.am_kol}{r}"))
        return pesan

    def hitung(self):
        """Hitung ulang semua hasil rumus yang terpengaruh, supaya angka langsung terlihat saat file dibuka."""
        L, D = self.bl, self.dc
        T = {}
        for b in self.blok.values():
            t = b["total"]
            nn = {k: 0 for k in "EFGHIJKLM"}
            m = lambda k, i: not (L.sel(f"{k}{i}") is None or L.nilai(f"{k}{i}") is None)
            f = {
                k: re.search(r":?([A-Z]+)(\d+):[A-Z]+(\d+)", (L.rumus(f"{k}{t}") or "").replace("$", ""))
                for k in "DEFGHIJKLM"
            }
            for k in nn:
                if f[k]:
                    nn[k] = sum(
                        1 for i in range(int(f[k][2]), int(f[k][3]) + 1) if i not in self._tot() and m(k, i)
                    )
            d = (
                sum(
                    x
                    for i in range(int(f["D"][2]), int(f["D"][3]) + 1)
                    for x in [L.nilai(f"D{i}")]
                    if isinstance(x, float)
                )
                if f["D"]
                else 0
            )
            khusus = "SUMPRODUCT" in (L.rumus(f"Q{t}") or "")
            pq = [
                (
                    sum((c["pcs"]) * sum(m(k, c["baris"]) for k in p) for c in b["komp"])
                    if khusus
                    else 2 * sum(nn[k] for k in p)
                )
                for p in ("EF", "HI", "KL")
            ]
            L.hasil(f"D{t}", d)
            for k in nn:
                L.hasil(f"{k}{t}", nn[k])
            L.hasil(f"P{t}", d)
            for k, v in zip("QRS", pq):
                L.hasil(f"{k}{t}", v)
            L.hasil(f"T{t}", pq[2] / d if d else "#DIV/0!")
            T[t] = (d, *pq)
        jum = collections.Counter()
        W = [0, 0, 0, 0]
        for n in range(self.aw, self.gt):
            for i, k in enumerate("DEFG"):
                q = re.search(r"![A-Z](\d+)$", D.rumus(f"{k}{n}") or "")
                if q:
                    D.hasil(f"{k}{n}", T.get(int(q[1]), (0, 0, 0, 0))[i])
            v = [D.nilai(f"{k}{n}") for k in "DEFGH"]
            v = [x if isinstance(x, float) else 0 for x in v]
            for k, x in zip("DEFGH", v):
                jum[k] += x
            for i in range(4):
                W[i] += v[i] * v[4]
            for k, x in (("L", v[2]), ("N", v[3]), ("P", v[0])):
                D.hasil(f"{k}{n}", x * v[4])
        g = self.gt
        for k in "DEFGH":
            D.hasil(f"{k}{g}", jum[k])
        for k, i in (("L", 2), ("N", 3), ("P", 0)):
            D.hasil(f"{k}{g}", W[i])
        r = [W[i] / W[0] if W[0] else 0 for i in (1, 2, 3)]
        D.hasil(f"J{self.aw}", r[0])
        D.hasil(f"L{g + 1}", r[1])
        D.hasil(f"N{g + 1}", r[2])
        if self.sm is not None:
            for k, x in zip((5, 6, 7), r):
                self.sm.hasil(f"D{k}", x)
            for row in self.sm.sd:
                for c in list(row):
                    f = c.find(Q + "f")
                    q = (
                        re.fullmatch(re.escape(self.rujuk_dc) + r"([BC])(\d+)", f.text or "")
                        if f is not None
                        else None
                    )
                    if q:
                        x = D.nilai(q[1] + q[2])
                        self.sm.hasil(c.get("r"), 0 if x is None else x)
        if self.am is not None:
            for k in "CDEFGHIJKLMN":
                for q, x in zip((4, 5, 6), r):
                    if (self.am.rumus(f"{k}{q}") or "").startswith("Summary!"):
                        self.am.hasil(f"{k}{q}", x)
        return r

    def _tot(self):
        """Nomor semua baris total di sheet bulan."""
        if len(getattr(self, "_t", ())) != len(self.blok):
            self._t = {b["total"] for b in self.blok.values()}
        return self._t

    def simpan(self, path):
        """Tulis report ke file baru. Bagian lain, termasuk grafik, disalin apa adanya."""
        self.bl.x.find(Q + "dimension").attrib["ref"] = re.sub(
            r"\d+$", str(max(self.bl.r)), self.bl.x.find(Q + "dimension").get("ref")
        )
        for L in (self.dc, self.sm, self.am, self.bl):
            if L is not None:
                self.isi[L.path] = L.bytes()
        for a in ("count", "uniqueCount"):
            self.ssx.attrib.pop(a, None)
        cp = self.wb.find(Q + "calcPr")
        if cp is not None:
            cp.set("fullCalcOnLoad", "1")
        tos = lambda x: etree.tostring(x, xml_declaration=True, encoding="UTF-8", standalone=True)
        self.isi["xl/sharedStrings.xml"] = tos(self.ssx)
        self.isi["xl/workbook.xml"] = tos(self.wb)
        if self.isi.pop("xl/calcChain.xml", None):  # urutan hitung dibuat ulang oleh Excel
            for p, a in (("[Content_Types].xml", "PartName"), ("xl/_rels/workbook.xml.rels", "Target")):
                x = etree.fromstring(self.isi[p])
                for e in list(x):
                    if (e.get(a) or "").endswith("calcChain.xml"):
                        x.remove(e)
                self.isi[p] = tos(x)
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            for n in self.urut:
                if n in self.isi:
                    z.writestr(n, self.isi[n])
