"""Logika report auto cutting. Sama dengan versi Colab, tanpa tanya jawab di layar."""
import re, os, io, glob, hashlib, zipfile, copy, calendar, shutil, tempfile, datetime as dt, difflib, collections, warnings
import openpyxl
from lxml import etree
from openpyxl.formula.translate import Translator
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
warnings.filterwarnings("ignore")

# ===================== PENGATURAN =====================
GEDUNG = ["A", "C", "D", "E", "H"]
MESIN_OKC = {"COMELZ", "EMMA", "GBOS", "WINWINGS"}      # selain ini: LASER, sisanya Manual
# Padanan yang sudah dikonfirmasi: (jenis, model, nama di file, padanan)
PADANAN_BAWAAN = [
    ("MODEL DAILY", "", "ADIZERO DROPSET PRO", "ADIZERO DROPSET PRO TRAINER W"),
    # hanya beda penulisan antara LPD dan report (qty di Data Cutting Oktober sama persis)
    ("MODEL LPD", "", "RUNFALCON 6 ATR WR M", "RUNFALCON 6 ATR M"),
    ("MODEL LPD", "", "RUNFALCON 6 ATR WR W", "RUNFALCON 6 ATR W"),
    ("KOMPONEN", "ADISTAR CONTROL 2 U", "RAM (Toecap & Collar Olay)",
     "Toe Cap (First Cut); Toe Cap (Re Cut); Collar Olay Lat/Med (First Cut); Collar Olay Lat/Med (Re Cut)"),
]

# ===================== NORMALISASI NAMA =====================
def teks(v): return re.sub(r"\s+", " ", str(v)).strip() if v is not None else ""
def padat(s): return re.sub(r"[^A-Z0-9]", "", s.upper())
def angka(v): return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0.0
def kosong(v): return v is None or teks(v) in ("", "-") or teks(v).startswith("#")

def urai_model(nama):
    """-> (nama dasar, {gender}, {lebar}). Contoh: RUNFALCON 6 M/W/WIDE."""
    s = teks(nama).upper()
    s = re.sub(r"(\d)\.0\b", r"\1", s)
    s = re.sub(r"^GC\b", "GRAND COURT", s)
    s = re.sub(r"\b(UNX|UN|UNISEX)\b", "U", s)
    s = re.sub(r"\b(INFANT|INF)\b", "I", s)
    s = re.sub(r"\bMW\b", "M/W", s)
    s = re.sub(r"(\d)([MWU])$", r"\1 \2", s)
    if re.search(r"/\s*WIDE\b", s):                       # M/W/WIDE = reguler + wide + extra wide
        lebar = {"REG", "WIDE", "XWIDE"}; s = re.sub(r"/\s*WIDE\b", " ", s)
    elif "EXTRA WIDE" in s: lebar = {"XWIDE"}; s = s.replace("EXTRA WIDE", " ")
    elif re.search(r"\bWIDE\b", s): lebar = {"WIDE"}; s = re.sub(r"\bWIDE\b", " ", s)
    else: lebar = {"REG"}
    s = teks(s)
    m = re.search(r"\s([MWUKJCI](?:/[MWUKJCI])*)$", s)
    gender = set(m[1].split("/")) if m else set()
    return padat(s[:m.start()] if m else s), gender, lebar

def cocok_model(nama, daftar):
    """Cari semua model di daftar yang dimaksud oleh nama."""
    b, g, l = urai_model(nama)
    return [x for x in daftar for (b2, g2, l2) in [urai_model(x)]
            if b == b2 and l2 <= l and (not g or g & g2)]

def urai_komp(nama):
    """-> (nama dasar, {sisi}, potongan ke-)"""
    s = " " + teks(nama).upper() + " "
    s = re.sub(r"\bRF\b", "REINF", s)
    s = re.sub(r"\bOLAY\b", "OVERLAY", s); s = re.sub(r"\bULAY\b", "UNDERLAY", s)
    s = re.sub(r"\bSTRIPE\b", "STRIPES", s)
    cut = 0
    if re.search(r"RE[- ]?CUT|\b(2ND|SECOND)\b", s): cut = 2
    elif re.search(r"\b(1ST|FIRST)\b", s): cut = 1
    s = re.sub(r"\bRE[- ]?CUT(T?ING|T)?\b|\b(1ST|2ND|FIRST|SECOND)\b(\s*(CUTT?|C/?D)\b)?", " ", s)
    sisi = set()
    if re.search(r"\bL/M\b|\bLM\b", s): sisi = {"L", "M"}; s = re.sub(r"\bL/M\b|\bLM\b", " ", s)
    if re.search(r"\bLAT(ERAL)?\b", s): sisi.add("L")
    if re.search(r"\bMED(IAL)?\b", s): sisi.add("M")
    s = re.sub(r"\bLAT(ERAL)?\b|\bMED(IAL)?\b", " ", s)
    return padat(s), sisi or {"L", "M"}, cut

def cocok_komp(nama, daftar):
    """Indeks komponen di daftar yang dimaksud oleh nama di daily."""
    b, sisi, cut = urai_komp(nama)
    c = [(i, urai_komp(x)) for i, x in enumerate(daftar)]
    c = [(i, p) for i, p in c if p[0] == b and p[1] & sisi]
    if cut:                                               # daily menyebut potongan tertentu
        return [i for i, p in c if p[2] == cut] or [i for i, p in c if p[2] == 0]
    polos = [i for i, p in c if p[2] == 0]                # ada baris biasa -> jangan ikutkan Recutt
    if polos: return polos
    return [i for i, p in c] if any(p[2] == 1 for i, p in c) else []   # First + Re Cut -> keduanya; hanya Recutt -> tanya

def sama_model(nama, daftar):
    """Model yang persis sama (dasar, gender, lebar) walau penulisannya berbeda."""
    p = urai_model(nama)
    return next((x for x in daftar if padat(x) == padat(nama)), None) or next((x for x in daftar if urai_model(x) == p), None)

def saran(nama, daftar, urai):
    k = urai(nama)[0]; best = (0, "")
    if urai is urai_model:                                # utamakan gender & lebar yang sama
        _, g, l = urai(nama)
        for syarat in (lambda p: (not g or not p[1] or p[1] & g) and p[2] <= l, lambda p: not g or not p[1] or p[1] & g):
            d = [x for x in daftar if syarat(urai(x))]
            if d: daftar = d; break
    elif not urai(nama)[2]: daftar = [x for x in daftar if urai(x)[2] != 2] or daftar   # jangan sarankan Recutt
    for x in daftar:
        k2 = urai(x)[0]
        r = difflib.SequenceMatcher(None, k, k2).ratio()
        if sorted(k) == sorted(k2): r = 1
        elif urai is urai_komp and min(len(k), len(k2)) >= 4 and (k.startswith(k2) or k2.startswith(k)): r = max(r, 0.8)
        if r > best[0]: best = (r, x)
    if best[0] < (0.75 if urai is urai_model else 0.6): return ""
    k2 = urai(best[1])[0]
    return "; ".join(x for x in daftar if urai(x)[0] == k2)

# ===================== PEMBACA FILE =====================
BULAN_ID = dict(januari=1, februari=2, maret=3, april=4, mei=5, juni=6, juli=7, agustus=8,
                september=9, oktober=10, november=11, desember=12)
def tanggal(v):
    if isinstance(v, dt.datetime): return v.date()
    m = re.search(r"(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})", teks(v))
    if m and m[2].lower() in BULAN_ID: return dt.date(int(m[3]), BULAN_ID[m[2].lower()], int(m[1]))
    return None

class Sheet:
    """Isi sheet + informasi baris tersembunyi (hanya sheet yang diperlukan yang dibaca)."""
    def __init__(self, wb, nama):
        ws = wb[nama]; self.nama = nama; self.sembunyi = ws.sheet_state != "visible"
        self.c = {}
        ws.reset_dimensions()
        for row in ws.iter_rows():
            for x in row:
                if x.value is not None: self.c[(x.row, x.column)] = x.value
        xml = wb._archive.read(ws._worksheet_path).decode("utf8", "ignore")
        self.baris_h = set()
        for t in re.findall(r"<row\b[^>]*>", xml):
            if re.search(r'\bhidden="(1|true)"', t):
                n = re.search(r'\br="(\d+)"', t)
                if n: self.baris_h.add(int(n[1]))
        self.maxr = max((r for r, _ in self.c), default=0)
        self.maxc = max((k for _, k in self.c), default=0)
    def g(self, r, k): return self.c.get((r, k))

H_MODEL = {"MODEL"}; H_KOMP = {"KOMPONEN", "COMPONENT"}
def baca_tabel(sh, mesin_awal, kol_hasil, mesin_dari=None):
    """Cari semua header MODEL+KOMPONEN(+HASIL) lalu ambil barisnya. Hasil: list dict."""
    out = []; tgl = None; mesin = mesin_awal; r = 1; judul_tgl = {}
    header = []
    for r in range(1, sh.maxr + 1):
        for k in range(1, sh.maxc + 1):
            v = sh.g(r, k)
            if v is None: continue
            t = teks(v).upper()
            if not header or t.startswith(("TGL", "DATE", "LAPORAN", "DAILY")):
                d = tanggal(v)
                if d and not tgl: tgl = d
            if t.startswith("SUMMARY"): return out        # rekap di bawah tabel (Gedung H) jangan ikut terbaca
            if t.startswith(("DAILY", "LAPORAN", "HASIL TARGET")):
                if "LASER" in t: mesin = "LASER"
                elif re.search(r"WIN\s*G?\s*WING|WING.?WING", t): mesin = "WINWINGS"
                elif "GBOS" in t: mesin = "GBOS"
                elif "COMELZ" in t: mesin = "COMELZ"
        baru = []
        for k in range(1, sh.maxc + 1):
            if teks(sh.g(r, k)).upper() in H_MODEL:
                kk = next((j for j in range(k + 1, k + 6) if teks(sh.g(r, j)).upper() in H_KOMP), None)
                if not kk: continue
                kh = next((j for j in range(kk + 1, sh.maxc + 1)
                           if teks(sh.g(r, j)).upper().startswith(kol_hasil)
                           and teks(sh.g(r, j)).upper() not in H_MODEL), None)
                baru.append(dict(m=k, k=kk, h=kh, no=max(1, k - 1), aktif=True, lm=None, lk=None,
                                 mesin=mesin, mc=None))
        if baru:
            for b in baru:                                # kolom hasil tidak boleh milik tabel sebelah
                lain = [x["m"] for x in baru if x["m"] > b["m"]]
                if b["h"] and lain and b["h"] > min(lain): b["h"] = None
            header = baru; continue
        for b in header:
            if not b["aktif"]: continue
            kiri = [teks(sh.g(r, j)).upper() for j in range(max(1, b["m"] - 6), b["m"])]
            dekat = teks(sh.g(r, b["no"])).upper()
            if dekat.startswith(("TOTAL", "GRAND", "SUMMARY", "SHIFT")) or \
               (len(header) == 1 and any(x.startswith(("TOTAL", "GRAND", "SUMMARY")) for x in kiri)):
                b["aktif"] = False; continue
            if mesin_dari and sh.g(r, mesin_dari): b["mc"] = teks(sh.g(r, mesin_dari)).upper()
            m, kp = sh.g(r, b["m"]), sh.g(r, b["k"])
            h = sh.g(r, b["h"]) if b["h"] else None
            if teks(m).startswith("#") or teks(kp).startswith("#"): continue
            hidden = sh.sembunyi or r in sh.baris_h
            # baris tanpa model & komponen: hanya di GBOS berarti lanjutan baris atas, selain itu baris total
            if kosong(m) and kosong(kp) and (b["mesin"] != "GBOS" or not angka(h)): continue
            if mesin_dari and kosong(m):                  # Gedung H: tiap baris punya model sendiri
                if b["h"] and angka(h) and not kosong(kp):
                    out.append(dict(tgl=tgl, mesin=b["mesin"], model="", komp=teks(kp), qty=angka(h),
                                    baris=r, hidden=hidden, qty_ada=True))
                continue
            if not kosong(m):
                b["lm"] = teks(m)
                if kosong(kp): b["lk"] = None
            if not kosong(kp): b["lk"] = teks(kp)
            if not b["lm"] or not b["lk"]: continue
            ms = b["mesin"]
            if (b["mc"] or "").startswith("EM"): ms = "EMMA"
            out.append(dict(tgl=tgl, mesin=ms, model=b["lm"], komp=b["lk"], qty=angka(h) if b["h"] else None,
                            baris=r, hidden=hidden, qty_ada=bool(b["h"]),
                            teks_h=teks(h) if isinstance(h, str) else ""))
    return out

def baca_data_laser(sh):
    """Gedung D, sheet DATA: satu baris per jam, mesin di kolom MC."""
    idx = {teks(sh.g(1, k)).upper(): k for k in range(1, sh.maxc + 1)}
    out = []
    for r in range(2, sh.maxr + 1):
        mc = teks(sh.g(r, idx["MC"])).upper()
        if mc == "LASER" or mc in MESIN_OKC - {"COMELZ"}:
            m, k = sh.g(r, idx["MODEL"]), sh.g(r, idx["COMPONENT"])
            if kosong(m) or kosong(k): continue
            out.append(dict(tgl=tanggal(sh.g(r, idx["TANGGAL"])), mesin=mc, model=teks(m), komp=teks(k),
                            qty=angka(sh.g(r, idx["HASIL"])), baris=r, qty_ada=True,
                            hidden=sh.sembunyi or r in sh.baris_h))
    return out

def kenali(wb):
    n = {s.strip().upper(): s for s in wb.sheetnames}
    if "PO DETAILS" in n: return "LPD"
    if "DATA CUTTING" in n: return "REPORT"
    if "PADANAN" in n: return "PADANAN"
    if any(s.startswith("COM LAS") for s in n): return "A"
    if "COMELZ&LASER" in n: return "C"
    if "COMELZ A" in n: return "D"
    if "COMELZ" in n:
        ws = wb[n["COMELZ"]]; ws.reset_dimensions(); isi = ""
        for i, row in enumerate(ws.iter_rows(max_row=3, max_col=12, values_only=True)):
            isi += " ".join(teks(v).upper() for v in row if v is not None) + " "
        if "BUILDING H" in isi: return "H"
        if "LAPORAN HASIL POTONG MESIN COMELZ" in isi: return "E"
    return None

def baca_daily(wb, ged):
    n = {s.strip().upper(): s for s in wb.sheetnames}; hasil = []
    def tambah(nama, rows):
        for x in rows: x["sheet"] = nama.strip(); hasil.append(x)
    if ged == "A":
        for s in wb.sheetnames:
            if s.strip().upper().startswith("COM LAS"): tambah(s, baca_tabel(Sheet(wb, s), "COMELZ", ("HASIL",)))
    elif ged == "C":
        tambah(n["COMELZ&LASER"], baca_tabel(Sheet(wb, n["COMELZ&LASER"]), "COMELZ", ("HASIL",)))
        for k in n:
            if k.startswith("GBOS"): tambah(n[k], baca_tabel(Sheet(wb, n[k]), "GBOS", ("HASIL",)))
    elif ged == "D":
        for k in ("COMELZ A", "COMELZ B"):
            if k in n: tambah(n[k], baca_tabel(Sheet(wb, n[k]), "COMELZ", ("TOTAL",)))
        if "DATA" in n: tambah(n["DATA"], baca_data_laser(Sheet(wb, n["DATA"])))
    elif ged == "E":
        tambah(n["COMELZ"], baca_tabel(Sheet(wb, n["COMELZ"]), "COMELZ", ("HASIL",)))
        if "LASER" in n: tambah(n["LASER"], baca_tabel(Sheet(wb, n["LASER"]), "LASER", ("HASIL",)))
    elif ged == "H":
        tambah(n["COMELZ"], baca_tabel(Sheet(wb, n["COMELZ"]), "COMELZ", ("TOTAL",), mesin_dari=2))
    return hasil

def baca_lpd(wb):
    ws = wb["PO Details"]; ws.reset_dimensions(); idx = None; q = collections.OrderedDict()
    for row in ws.iter_rows(values_only=True):
        if idx is None:
            u = [teks(v).upper() for v in row]
            if "MODEL NAME" in u and "QTY" in u: idx = (u.index("MODEL NAME"), u.index("QTY"))
            continue
        if len(row) > max(idx) and not kosong(row[idx[0]]):
            q[teks(row[idx[0]])] = q.get(teks(row[idx[0]]), 0) + angka(row[idx[1]])
    return dict(sorted(q.items()))

def baca_padanan(wb):
    out = []; ws = wb["PADANAN"]; ws.reset_dimensions()
    for i, row in enumerate(ws.iter_rows(values_only=True)):
        row = [teks(v) for v in list(row)[:6]] + [""] * 6
        if i == 0 or not row[2]: continue
        out.append(dict(jenis=row[0].upper(), model=row[1], nama=row[2], padanan=row[3], ok=row[4].upper(), contoh=row[5]))
    return out


def kunci_m(j, m): return "*" if m == "*" else urai_model(m)[0] if j == "KOMPONEN" else padat(m)
def kunci_n(j, n):
    if j == "KOMPONEN":
        b, s, c = urai_komp(n); return f'{b}|{"".join(sorted(s))}|{c}'
    return padat(re.sub(r"(\d)\.0\b", r"\1", teks(n).upper()))
def kunci(j, m, n): return (j, kunci_m(j, m), kunci_n(j, n))

# ===================== PEMBACA PFC (PDF) =====================
def baca_pfc(path):
    """Halaman Cutting Die Specification -> [(komponen, pcs, OKC/Laser/Manual, mesin)]"""
    try: import pymupdf
    except ImportError: import fitz as pymupdf
    hasil = []; ada_hal = False
    with pymupdf.open(path) as pdf:
        for hal in pdf:
            L = []
            for b in hal.get_text("dict")["blocks"]:
                for l in b.get("lines", []):
                    t = teks("".join(s["text"] for s in l["spans"]))
                    if t: L.append((*l["bbox"], t))
            if not any("CUTTING DIE SPECIFICATION" in x[4].upper() for x in L): continue
            kh = next((x for x in L if x[4].upper().startswith("COMPONENT NAME")), None)
            ph = next((x for x in L if x[4].upper().startswith("PIECE")), None)
            if not kh: continue
            ada_hal = True
            tengah = lambda x: (x[1] + x[3]) / 2
            batas = ph[0] - 5 if ph else kh[2] + 60
            nomor = [x for x in L if re.fullmatch(r"\d{1,3}", x[4]) and x[2] < kh[0] and x[1] > kh[1]]
            nomor.sort(key=lambda x: x[1]); baris = []
            for n in nomor:                               # tabel atas: nomor, nama, pcs
                if baris and int(n[4]) != baris[-1][0] + 1: break
                nm = sorted((x for x in L if abs(tengah(x) - tengah(n)) < 5 and n[2] < x[0] < batas), key=lambda x: x[0])
                if not nm: break
                pc = next((x for x in L if ph and abs(tengah(x) - tengah(n)) < 5 and ph[0] - 15 < x[0] < ph[2] + 15
                           and re.fullmatch(r"\d+", x[4])), None)
                baris.append((int(n[4]), " ".join(x[4] for x in nm), int(pc[4]) if pc else 2, n[3]))
            if not baris: continue
            bawah = max(b[3] for b in baris); kotak = []
            for no, nm, pc, _ in baris:                   # kotak gambar tiap komponen
                c = [x for x in L if x[4] == str(no) and x[1] > bawah and
                     any(y[4].upper() == nm.upper() and abs(tengah(y) - tengah(x)) < 6 and y[0] > x[0] for y in L)]
                if c: kotak.append((no, c[0][0], c[0][1]))
            mesin = collections.defaultdict(list); jangkar = [x for x in L if x[4].upper().startswith("CUTT. MACHINE")]
            for j in jangkar:
                k = [q for q in kotak if q[1] <= j[0] and q[2] < j[1]]
                if not k: continue
                y = max(q[2] for q in k); k = [q for q in k if abs(q[2] - y) < 15]; no = max(k, key=lambda q: q[1])[0]
                for x in sorted(L, key=lambda x: x[1]):
                    if j[0] - 20 < x[0] < j[0] + 30 and j[3] - 2 < x[1] < j[3] + 55 and re.search("[A-Za-z]{3}", x[4]): mesin[no].append(x[4])
            for no, nm, pc, _ in baris:
                m = " ".join(mesin[no]).upper()
                d = "OKC" if re.search(r"COMELZ|\bEMM?A\b|GBOS|WIN\s*-?G?\s*-?WING|WING.?WING", m) else "Laser" if "LASER" in m else "Manual"
                hasil.append((nm, pc, d, ", ".join(mesin[no])))
    if not ada_hal: raise ValueError("Halaman Cutting Die Specification tidak ditemukan, atau PDF-nya hasil scan (teksnya tidak bisa dibaca).")
    if not hasil: raise ValueError("Halaman Cutting Die Specification ada, tetapi daftar komponennya tidak terbaca.")
    return hasil

# ===================== REPORT BULANAN (diedit langsung agar grafik & format tetap utuh) =====================
NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"; Q = "{%s}" % NS
RID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
NAMA_BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober", "November", "Desember"]
BULAN_EN = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
SINGKAT = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
def kol(ref): return re.match(r"[A-Z]+", ref)[0]
def nkol(k):
    n = 0
    for c in k: n = n * 26 + ord(c) - 64
    return n

class Lembar:
    def __init__(self, buku, nama, path):
        self.b = buku; self.nama = nama; self.path = path; self.x = etree.fromstring(buku.isi[path], etree.XMLParser(huge_tree=True, resolve_entities=False, no_network=True))
        self.sd = self.x.find(Q + "sheetData"); self.r = {int(r.get("r")): r for r in self.sd}
        self._buka_shared()
    def _buka_shared(self):
        induk = {}
        for r in self.sd:
            for c in r:
                f = c.find(Q + "f")
                if f is None or f.get("t") != "shared": continue
                if f.text: induk[f.get("si")] = ("=" + f.text, c.get("r"))
                else:
                    t, asal = induk[f.get("si")]; f.text = Translator(t, origin=asal).translate_formula(c.get("r"))[1:]
                for a in ("t", "si", "ref"): f.attrib.pop(a, None)
    def baris(self, n):
        if n not in self.r:
            e = etree.Element(Q + "row", r=str(n)); lebih = [k for k in self.r if k > n]
            if lebih: self.r[min(lebih)].addprevious(e)
            else: self.sd.append(e)
            self.r[n] = e
        return self.r[n]
    def sel(self, ref, buat=False):
        n = int(re.search(r"\d+", ref)[0])
        if n not in self.r and not buat: return None
        row = self.baris(n); k = nkol(kol(ref))
        for c in row:
            q = nkol(kol(c.get("r")))
            if q == k: return c
            if q > k:
                if not buat: return None
                e = etree.Element(Q + "c", r=ref); c.addprevious(e); return e
        if not buat: return None
        e = etree.SubElement(row, Q + "c", r=ref); return e
    def nilai(self, ref):
        c = self.sel(ref)
        if c is None: return None
        v = c.find(Q + "v"); t = c.get("t")
        if t == "inlineStr": return "".join(c.itertext())
        if v is None or v.text is None: return None
        if t == "s": return self.b.ss[int(v.text)]
        if t in ("str", "e"): return v.text
        return float(v.text)
    def rumus(self, ref):
        c = self.sel(ref); f = c.find(Q + "f") if c is not None else None
        return f.text if f is not None else None
    def gaya(self, ref):
        c = self.sel(ref); return c.get("s") if c is not None else None
    def set(self, ref, v=None, f=None, s=None):
        """Isi sel. v = nilai (juga dipakai sebagai hasil rumus), f = rumus, s = gaya."""
        c = self.sel(ref, True)
        for e in list(c): c.remove(e)
        c.attrib.pop("t", None)
        if s is not None: c.set("s", s)
        if f is not None: etree.SubElement(c, Q + "f").text = f
        if v is None or v == "": return
        e = etree.SubElement(c, Q + "v")
        if isinstance(v, str):
            if v.startswith("#"): c.set("t", "e"); e.text = v
            elif f is not None: c.set("t", "str"); e.text = v
            else: c.set("t", "s"); e.text = str(self.b.teks_baru(v))
        else: e.text = repr(int(v)) if float(v).is_integer() else repr(float(v))
    def hasil(self, ref, v):                              # perbarui hasil hitungan tanpa mengubah rumus
        f = self.rumus(ref)
        if f is not None: self.set(ref, v, f, self.gaya(ref))
    def bytes(self):
        return etree.tostring(self.x, xml_declaration=True, encoding="UTF-8", standalone=True)

class Report:
    def __init__(self, path):
        with zipfile.ZipFile(path) as z: self.urut = z.namelist(); self.isi = {n: z.read(n) for n in self.urut}
        self.wb = etree.fromstring(self.isi["xl/workbook.xml"])
        rel = {r.get("Id"): r.get("Target") for r in etree.fromstring(self.isi["xl/_rels/workbook.xml.rels"])}
        self.path = {s.get("name"): "xl/" + rel[s.get(RID)].replace("/xl/", "") for s in self.wb.find(Q + "sheets")}
        self.ssx = etree.fromstring(self.isi["xl/sharedStrings.xml"])
        self.ss = ["".join(t.text or "" for t in si.iter(Q + "t")) for si in self.ssx]; self.ssi = {}
        st = etree.fromstring(self.isi["xl/styles.xml"])
        isi = []
        for f in st.find(Q + "fills"):
            g = f.find(".//" + Q + "fgColor"); isi.append(g.get("rgb") if g is not None and g.get("rgb") else "")
        self.warna = [isi[int(x.get("fillId", 0))] for x in st.find(Q + "cellXfs")]
        self.dc = Lembar(self, "Data Cutting", self.path["Data Cutting"])
        self.sm = Lembar(self, "Summary", self.path["Summary"]) if "Summary" in self.path else None
        self.am = Lembar(self, "ALL Monthly", self.path["ALL Monthly"]) if "ALL Monthly" in self.path else None
        rujuk = collections.Counter(m for r in self.dc.x.iter(Q + "f") for m in re.findall(r"^'?([^'!]+)'?!\$?[PQRS]\$?\d+$", r.text or ""))
        self.nama_bulan = rujuk.most_common(1)[0][0]
        self.bl = Lembar(self, self.nama_bulan, self.path[self.nama_bulan])
        self._baca()
    def teks_baru(self, v):
        if v not in self.ssi:
            si = etree.SubElement(self.ssx, Q + "si"); t = etree.SubElement(si, Q + "t"); t.text = v
            t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve"); self.ss.append(v); self.ssi[v] = len(self.ss) - 1
        return self.ssi[v]
    def warna_sel(self, L, ref):
        s = L.gaya(ref); return self.warna[int(s)] if s else ""
    def _baca(self):
        L = self.bl; self.blok = collections.OrderedDict(); komp = []; self.ujung = 5
        for n in sorted(L.r):
            if n < 6: continue
            c = L.nilai(f"C{n}"); b = L.nilai(f"B{n}")
            if not kosong(c):
                x = [L.nilai(f"{k}{n}") for k in "DEFGKLM"]
                komp.append(dict(baris=n, nama=teks(c), pcs=x[0] or 0, dev="OKC" if x[1] else "Laser" if x[2] else "Manual" if x[3] else "",
                                 lama="OKC" if x[4] else "Laser" if x[5] else "Manual" if x[6] else ""))
            elif komp and isinstance(b, str) and not kosong(b):
                nm = teks(b)
                if nm in self.blok: nm += f" (baris {n})"
                self.blok[nm] = dict(nama=nm, total=n, awal=komp[0]["baris"], komp=komp); komp = []; self.ujung = n
        D = self.dc; self.baris = collections.OrderedDict(); self.dobel = []; aw = None
        for n in sorted(D.r):
            b = D.nilai(f"B{n}")
            if teks(b).upper() == "MODEL NAME": aw = n + 2; continue
            if aw is None or n < aw: continue
            if teks(b).upper().startswith("GRAND TOTAL"): self.gt = n; break
            if kosong(b): continue
            if teks(b) in self.baris: self.dobel.append((teks(b), n))
            else: self.baris[teks(b)] = n
        self.aw = aw
        t2n = {v["total"]: k for k, v in self.blok.items()}; self.ref = {}
        for m, n in self.baris.items():
            f = re.search(r"!\$?P\$?(\d+)$", D.rumus(f"D{n}") or "")
            if f and int(f[1]) in t2n: self.ref[m] = t2n[int(f[1])]

    # ---------- menulis ----------
    def tambah_blok(self, nama, komp, ie=None):
        """komp: [(nama, pcs, dev)]. Ditaruh paling bawah sheet bulan supaya baris lama tidak bergeser."""
        L = self.bl
        acuan = next((b for b in self.blok.values() if self.warna_sel(L, f'B{b["total"]}') == "FF00B050" and b["awal"] < b["total"]),
                     next(reversed(self.blok.values())))
        ka, kt = L.r[acuan["awal"]], L.r[acuan["total"]]
        sx = next((L.gaya(f'{k}{acuan["awal"]}') for k in "EFGHIJKLM" if L.nilai(f'{k}{acuan["awal"]}')), None)
        so = next((L.gaya(f'{k}{acuan["awal"]}') for k in "EFGHIJKLM" if not L.nilai(f'{k}{acuan["awal"]}')), None)
        mulai = self.ujung + 1; akhir = mulai + len(komp) - 1; tot = akhir + 1
        def tiru(asal, n):
            if n in L.r: L.sd.remove(L.r.pop(n))
            e = L.baris(n)
            for a, v in asal.attrib.items():
                if a != "r": e.set(a, v)
            for c in asal:
                if nkol(kol(c.get("r"))) <= 21:
                    q = etree.SubElement(e, Q + "c", r=kol(c.get("r")) + str(n))
                    if c.get("s"): q.set("s", c.get("s"))
        daftar = []
        for i, (nm, pcs, dev) in enumerate(komp):
            n = mulai + i; tiru(ka, n)
            L.set(f"B{n}", i + 1, s=L.gaya(f"B{n}")); L.set(f"C{n}", nm, s=L.gaya(f"C{n}")); L.set(f"D{n}", pcs, s=L.gaya(f"D{n}"))
            for k in "EFGHIJKLM": L.set(f"{k}{n}", s=so)
            if dev: L.set({"OKC": "E", "Laser": "F", "Manual": "G"}[dev] + str(n), "X", s=sx)
            if ie and ie[i]: L.set(ie[i] + str(n), "X", s=sx)
            daftar.append(dict(baris=n, nama=nm, pcs=pcs, dev=dev, lama=""))
        tiru(kt, tot)
        L.set(f"B{tot}", nama, s=L.gaya(f"B{tot}")); L.set(f"O{tot}", nama, f"B{tot}", L.gaya(f"O{tot}"))
        mc = L.x.find(Q + "mergeCells"); etree.SubElement(mc, Q + "mergeCell", ref=f"B{tot}:C{tot}"); mc.set("count", str(len(mc)))
        self.blok[nama] = dict(nama=nama, total=tot, awal=mulai, komp=daftar, baru=True); self.ujung = tot
        self._rumus_total(nama)
        cf = L.x.find(Q + "conditionalFormatting")        # warna kotak x sama seperti blok lain
        dxf = cf.find(Q + "cfRule").get("dxfId") if cf is not None else None
        if dxf:
            pr = max(int(r.get("priority")) for r in L.x.iter(Q + "cfRule")) + 1
            e = etree.Element(Q + "conditionalFormatting", sqref=f"E{mulai}:M{tot}")
            r = etree.SubElement(e, Q + "cfRule", type="containsText", dxfId=dxf, priority=str(pr), operator="containsText", text="x")
            etree.SubElement(r, Q + "formula").text = f'NOT(ISERROR(SEARCH("x",E{mulai})))'; cf.addprevious(e)
    def _rumus_total(self, nama):
        b = self.blok[nama]; L = self.bl; t, a, z = b["total"], b["awal"], b["total"] - 1
        L.set(f"D{t}", 0, f"SUM(D{a}:D{z})", L.gaya(f"D{t}"))
        for k in "EFGHIJKLM": L.set(f"{k}{t}", 0, f"SUBTOTAL(3,{k}{a}:{k}{z})", L.gaya(f"{k}{t}"))
        L.set(f"P{t}", 0, f"D{t}", L.gaya(f"P{t}")); dua = all(c["pcs"] == 2 for c in b["komp"])
        for k, p, q in (("Q", "E", "F"), ("R", "H", "I"), ("S", "K", "L")):
            if b.get("baru") and not dua: f = f'SUMPRODUCT(({p}{a}:{q}{z}<>"")*D{a}:D{z})'
            else: f = f"SUM({p}{t}:{q}{t})*2"
            L.set(f"{k}{t}", 0, f, L.gaya(f"{k}{t}"))
        L.set(f"T{t}", 0, f"S{t}/D{t}" if b.get("baru") and not dua else f"(K{t}+L{t})*2/D{t}", L.gaya(f"T{t}"))
    def cek_rumus(self, nama):
        """Rumus total yang rentangnya tidak pas dengan bloknya diperbaiki. True jika ada perbaikan."""
        b = self.blok[nama]; t, a, z = b["total"], b["awal"], b["total"] - 1
        for k in "DEFGHIJKLM":
            f = (self.bl.rumus(f"{k}{t}") or "").replace("$", "")
            if not re.search(rf"\b{k}{a}:{k}{z}\b", f): self._rumus_total(nama); return True
        return False
    def isi_actual(self, nama, tanda):
        """tanda: list 'OKC'/'Laser'/'Manual'/None per komponen."""
        L = self.bl
        for c, a in zip(self.blok[nama]["komp"], tanda):
            n = c["baris"]; g = [L.gaya(f"{k}{n}") for k in "KLM"]
            sx = next((L.gaya(f"{k}{n}") for k in "KLMGEFHIJ" if L.nilai(f"{k}{n}")), None)
            so = next((L.gaya(f"{k}{n}") for k in "KLM" if not L.nilai(f"{k}{n}")), None)
            for k, w, s in zip("KLM", ("OKC", "Laser", "Manual"), g):
                if a == w: L.set(f"{k}{n}", "x", s=sx or s)
                elif L.nilai(f"{k}{n}"): L.set(f"{k}{n}", s=so or s)
    def isi_lpd(self, lpd2baris, qty, m2blok):
        """lpd2baris: {model LPD: nama baris Data Cutting}. Model tanpa baris ditambahkan (hijau)."""
        D = self.dc; aw = self.aw; baru = [m for m in qty if m not in lpd2baris]; n0 = len(baru); gt = self.gt
        cari = lambda w, q: next((r for r in self.baris.values() if self.warna_sel(D, f"B{r}") == w and q(r)), None)
        merah = cari("FFFF0000", lambda r: D.nilai(f"C{r}")); hijau = cari("FF92D050", lambda r: D.nilai(f"H{r}"))
        biasa = next((r for r in self.baris.values() if D.nilai(f"H{r}") and self.warna_sel(D, f"B{r}") not in ("FFFF0000", "FF92D050")), None)
        merah, hijau, biasa = [x or aw for x in (merah, hijau, biasa)]
        if n0: self._geser(gt, n0)
        gaya = {r: {k: D.gaya(f"{k}{r}") for k in "ABCDEFGHJLNP"} for r in (merah, hijau, biasa)}
        def pakai(n, r, kolom="BCDEFGH"):
            for k in kolom:
                if gaya[r].get(k): D.sel(f"{k}{n}", True).set("s", gaya[r][k])
        def rujuk(n, m):
            b = m2blok.get(m)
            for k, p in zip("DEFG", "PQRS"):
                if b: D.set(f"{k}{n}", 0, f"{self.nama_bulan}!{p}{self.blok[b]['total']}", D.gaya(f"{k}{n}"))
                else: D.set(f"{k}{n}", s=D.gaya(f"{k}{n}"))
        jalan = {b: m for m, b in lpd2baris.items()}
        for b, n in list(self.baris.items()) + [(None, n) for _, n in self.dobel]:
            if b in jalan:
                if self.warna_sel(D, f"B{n}") == "FFFF0000" or D.nilai(f"C{n}"): pakai(n, biasa)
                D.set(f"C{n}", s=D.gaya(f"C{n}")); rujuk(n, jalan[b]); D.set(f"H{n}", qty[jalan[b]], s=D.gaya(f"H{n}"))
            else:
                pakai(n, merah); D.set(f"C{n}", "NOT RUNNING", s=D.gaya(f"C{n}")); D.set(f"H{n}", s=D.gaya(f"H{n}"))
        for i, m in enumerate(baru):
            n = gt + i; D.baris(n)
            for k in "ABCDEFGHJLNP":
                if gaya[hijau].get(k): D.sel(f"{k}{n}", True).set("s", gaya[hijau][k])
            D.set(f"B{n}", m, s=D.gaya(f"B{n}")); rujuk(n, m); D.set(f"H{n}", qty[m], s=D.gaya(f"H{n}"))
            for k, p in (("L", "F"), ("N", "G"), ("P", "D")): D.set(f"{k}{n}", 0, f"+{p}{n}*H{n}", D.gaya(f"{k}{n}"))
        self.gt = gt + n0; return baru
    def _geser(self, gt, n):
        """Sisipkan n baris sebelum GRAND TOTAL di Data Cutting dan sesuaikan semua rujukannya."""
        D = self.dc
        for r in sorted((k for k in D.r if k >= gt), reverse=True):
            e = D.r.pop(r); e.set("r", str(r + n)); D.r[r + n] = e
            for c in e: c.set("r", kol(c.get("r")) + str(r + n))
        naik = lambda s, awalan="": re.sub(awalan + r"(\$?[A-Z]{1,3}\$?)(\d+)\b", lambda m: m[0][:m.start(1) - m.start()] + m[1] + str(int(m[2]) + (n if int(m[2]) >= gt else 0)), s)
        for f in D.x.iter(Q + "f"):
            if not f.text or "!" in f.text: continue
            f.text = re.sub(rf"(\$?([A-Z]+)\$?{self.aw}:\$?\2\$?){gt - 1}\b", rf"\g<1>{gt - 1 + n}", naik(f.text, r"(?<![A-Za-z#])"))
        for t in ("autoFilter", "dimension"):
            e = D.x.find(Q + t)
            if e is not None: e.set("ref", naik(e.get("ref")))
        for d in self.wb.iter(Q + "definedName"):
            if d.text and "'Data Cutting'!" in d.text: d.text = ":".join(naik(p) if i else naik(p, r"(?<=!)") for i, p in enumerate(d.text.split(":")))
        if self.sm is not None:
            S = self.sm
            for f in S.x.iter(Q + "f"):
                if f.text and "'Data Cutting'!" in f.text: f.text = naik(f.text, r"(?<=!)")
            ada = [int(re.search(r"\d+", c.get("r"))[0]) for r in S.sd for c in r if kol(c.get("r")) == "T" and c.find(Q + "f") is not None]
            if ada:                                       # daftar Model - Remark di Summary ikut bertambah
                z = max(ada); g1, g2 = S.gaya(f"T{z}"), S.gaya(f"U{z}"); u = S.rumus(f"U{z + 1}"); gu = S.gaya(f"U{z + 1}")
                if u: S.set(f"U{z + 1}")
                for i in range(n):
                    S.set(f"T{z + 1 + i}", "", f"'Data Cutting'!B{gt + i}", g1); S.set(f"U{z + 1 + i}", 0, f"'Data Cutting'!C{gt + i}", g2)
                if u: S.set(f"U{z + 1 + n}", 0, u, gu)
                for c in S.x.iter(Q + "conditionalFormatting"): c.set("sqref", re.sub(rf"U{z + 1}\b", f"U{z + 1 + n}", c.get("sqref")))
    def ganti_bulan(self, bulan):
        """Pakai report bulan lalu sebagai acuan bulan baru: ganti nama sheet, label, dan kolom ALL Monthly."""
        th, bl = int(bulan[:4]), int(bulan[5:]) - 1; lama = self.nama_bulan; baru = NAMA_BULAN[bl]; pesan = []
        kini = [i for i in range(12) if lama.strip().lower() in (NAMA_BULAN[i].lower(), BULAN_EN[i].lower())]
        beda = not kini or kini[0] != bl
        if beda:
            if baru in self.path: raise SystemExit(f"Sheet {baru} sudah ada di report acuan.")
            for s in self.wb.find(Q + "sheets"):
                if s.get("name") == lama: s.set("name", baru)
            for d in self.wb.iter(Q + "definedName"):
                if d.text: d.text = re.sub(rf"'?{re.escape(lama)}'?!", baru + "!", d.text)
            for L in (self.dc, self.sm, self.am):
                if L is None: continue
                for f in L.x.iter(Q + "f"):
                    if f.text: f.text = re.sub(rf"'?{re.escape(lama)}'?!", baru + "!", f.text)
            self.nama_bulan = baru; h = self.aw - 1
            self.dc.set(f"C{h}", BULAN_EN[bl], s=self.dc.gaya(f"C{h}"))
            for k in "JLNP": self.dc.set(f"{k}{h}", SINGKAT[bl], s=self.dc.gaya(f"{k}{h}"))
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
                        if beda: self.am.set(f"{k}{r}", self.am.nilai(f"{k}{r}"), s=self.am.gaya(f"{k}{r}"))   # bekukan angka bulan lalu
                        else: pesan.append(f"ALL Monthly {k}{r} ({self.am.nilai(f'{k}3')}) memakai rumus bulan berjalan, jadi angkanya ikut berubah. Sebaiknya diisi angka tetap.")
            for r in (4, 5, 6): self.am.set(f"{self.am_kol}{r}", 0, f"Summary!D{r + 1}", self.am.gaya(f"{self.am_kol}{r}"))
        return pesan
    def hitung(self):
        """Hitung ulang semua hasil rumus yang terpengaruh, supaya angka langsung terlihat saat file dibuka."""
        L, D = self.bl, self.dc; T = {}
        for b in self.blok.values():
            t, a = b["total"], b["awal"]; rg = range(a, t)
            nn = {k: 0 for k in "EFGHIJKLM"}
            m = lambda k, i: not (L.sel(f"{k}{i}") is None or L.nilai(f"{k}{i}") is None)
            f = {k: re.search(r":?([A-Z]+)(\d+):[A-Z]+(\d+)", (L.rumus(f"{k}{t}") or "").replace("$", "")) for k in "DEFGHIJKLM"}
            for k in nn:
                if f[k]: nn[k] = sum(1 for i in range(int(f[k][2]), int(f[k][3]) + 1) if i not in self._tot() and m(k, i))
            d = sum(x for i in range(int(f["D"][2]), int(f["D"][3]) + 1) for x in [L.nilai(f"D{i}")] if isinstance(x, float)) if f["D"] else 0
            khusus = "SUMPRODUCT" in (L.rumus(f"Q{t}") or "")
            pq = [sum((c["pcs"]) * sum(m(k, c["baris"]) for k in p) for c in b["komp"]) if khusus else 2 * sum(nn[k] for k in p) for p in ("EF", "HI", "KL")]
            L.hasil(f"D{t}", d)
            for k in nn: L.hasil(f"{k}{t}", nn[k])
            L.hasil(f"P{t}", d)
            for k, v in zip("QRS", pq): L.hasil(f"{k}{t}", v)
            L.hasil(f"T{t}", pq[2] / d if d else "#DIV/0!"); T[t] = (d, *pq)
        jum = collections.Counter(); W = [0, 0, 0, 0]
        for n in range(self.aw, self.gt):
            for i, k in enumerate("DEFG"):
                q = re.search(r"![A-Z](\d+)$", D.rumus(f"{k}{n}") or "")
                if q: D.hasil(f"{k}{n}", T.get(int(q[1]), (0, 0, 0, 0))[i])
            v = [D.nilai(f"{k}{n}") for k in "DEFGH"]; v = [x if isinstance(x, float) else 0 for x in v]
            for k, x in zip("DEFGH", v): jum[k] += x
            for i in range(4): W[i] += v[i] * v[4]
            for k, x in (("L", v[2]), ("N", v[3]), ("P", v[0])): D.hasil(f"{k}{n}", x * v[4])
        g = self.gt
        for k in "DEFGH": D.hasil(f"{k}{g}", jum[k])
        for k, i in (("L", 2), ("N", 3), ("P", 0)): D.hasil(f"{k}{g}", W[i])
        r = [W[i] / W[0] if W[0] else 0 for i in (1, 2, 3)]
        D.hasil(f"J{self.aw}", r[0]); D.hasil(f"L{g + 1}", r[1]); D.hasil(f"N{g + 1}", r[2])
        if self.sm is not None:
            for k, x in zip((5, 6, 7), r): self.sm.hasil(f"D{k}", x)
            for row in self.sm.sd:
                for c in list(row):
                    f = c.find(Q + "f"); q = re.fullmatch(r"'Data Cutting'!([BC])(\d+)", f.text or "") if f is not None else None
                    if q: x = D.nilai(q[1] + q[2]); self.sm.hasil(c.get("r"), 0 if x is None else x)
        if self.am is not None:
            for k in "CDEFGHIJKLMN":
                for q, x in zip((4, 5, 6), r):
                    if (self.am.rumus(f"{k}{q}") or "").startswith("Summary!"): self.am.hasil(f"{k}{q}", x)
        return r
    def _tot(self):
        if len(getattr(self, "_t", ())) != len(self.blok): self._t = {b["total"] for b in self.blok.values()}
        return self._t
    def simpan(self, path):
        self.bl.x.find(Q + "dimension").attrib["ref"] = re.sub(r"\d+$", str(max(self.bl.r)), self.bl.x.find(Q + "dimension").get("ref"))
        for L in (self.dc, self.sm, self.am, self.bl):
            if L is not None: self.isi[L.path] = L.bytes()
        for a in ("count", "uniqueCount"): self.ssx.attrib.pop(a, None)
        cp = self.wb.find(Q + "calcPr")
        if cp is not None: cp.set("fullCalcOnLoad", "1")
        tos = lambda x: etree.tostring(x, xml_declaration=True, encoding="UTF-8", standalone=True)
        self.isi["xl/sharedStrings.xml"] = tos(self.ssx); self.isi["xl/workbook.xml"] = tos(self.wb)
        if self.isi.pop("xl/calcChain.xml", None):        # urutan hitung dibuat ulang oleh Excel
            for p, a in (("[Content_Types].xml", "PartName"), ("xl/_rels/workbook.xml.rels", "Target")):
                x = etree.fromstring(self.isi[p])
                for e in list(x):
                    if (e.get(a) or "").endswith("calcChain.xml"): x.remove(e)
                self.isi[p] = tos(x)
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            for n in self.urut:
                if n in self.isi: z.writestr(n, self.isi[n])

# ===================== TAHAP PROSES (tanpa tanya jawab, dipakai server web) =====================
class Acuan:
    """Ringkasan report acuan yang ringan, cukup untuk memetakan model dan komponen."""
    def __init__(self, d):
        self.blok = collections.OrderedDict((b["nama"], dict(b, komp=[dict(c) for c in b["komp"]])) for b in d["blok"])
        self.baris = collections.OrderedDict(d["baris"]); self.ref = dict(d["ref"]); self.dobel = d["dobel"]; self.nama_bulan = d["nama_bulan"]
    def tambah_blok(self, nama, komp, ie=None):
        self.blok[nama] = dict(nama=nama, total=0, awal=0, baru=True, komp=[dict(baris=0, nama=a, pcs=b, dev=c, lama="", ie=ie[i] if ie else None) for i, (a, b, c) in enumerate(komp)])

def ringkas_report(path):
    R = Report(path)
    for b in R.blok.values():
        for c in b["komp"]: c["ie"] = next((k for k in "HIJ" if R.bl.nilai(f'{k}{c["baris"]}')), None)
    return dict(blok=list(R.blok.values()), baris=list(R.baris.items()), ref=R.ref, dobel=R.dobel, nama_bulan=R.nama_bulan)

def baca_file(path):
    """Kenali satu file Excel dan ambil isinya: {jenis, ...} yang bisa disimpan sebagai JSON."""
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        jn = kenali(wb)
        if jn is None: raise ValueError("Jenis file tidak dikenali. Yang bisa dibaca: LPD, report bulanan, daily Gedung A/C/D/E/H, dan padanan nama.")
        if jn == "LPD":
            q = {k: v for k, v in baca_lpd(wb).items() if v}
            if not q: raise ValueError("Sheet PO Details ada, tetapi qty per modelnya tidak terbaca.")
            return dict(jenis="LPD", lpd=q)
        if jn == "PADANAN": return dict(jenis="PADANAN", padanan=baca_padanan(wb))
        if jn != "REPORT":
            x = baca_daily(wb, jn)
            if not x: raise ValueError(f"Terbaca sebagai daily Gedung {jn}, tetapi tidak ada baris datanya. Cek apakah formatnya berubah.")
            for y in x: y["tgl"] = y["tgl"].isoformat() if y["tgl"] else None
            return dict(jenis=jn, baris=x)
    finally: wb.close()
    return dict(jenis="REPORT", acuan=ringkas_report(path))

def siapkan(bulan, lpd, rep, daily, kamus, pustaka, lewati, tunda):
    """lpd: {model: qty}. rep: Acuan atau Report. daily: [(nama file, gedung, baris)]. Hasil: S lengkap."""
    S = dict(bulan=bulan, warn=[], lpd=lpd, rep=rep, mentah=[], data=[], berkas=[]); w = lambda k, i, s="": S["warn"].append((k, i, s))
    luar = collections.Counter(); asal = collections.defaultdict(set)
    for nm, ged, baris in daily:
        x = [dict(y, ged=ged, file=nm, tgl=dt.date.fromisoformat(y["tgl"]) if y["tgl"] else None) for y in baris]; S["mentah"] += x
        tg = sorted({y["tgl"] for y in x if y["tgl"]})
        for t in tg: asal[ged, t].add(nm)
        S["berkas"].append((nm, "Daily Gedung " + ged, ", ".join(t.strftime("%d/%m/%Y") for t in tg), len(x), sum(y["qty"] or 0 for y in x if not y["hidden"])))
    for (g, t), f in sorted(asal.items()):
        if len(f) > 1 and t.strftime("%Y-%m") == bulan: w("File", f"Gedung {g} tanggal {t:%d/%m/%Y} ada di {len(f)} file: {', '.join(sorted(f))}. Tanda x tidak terpengaruh, tetapi qty di Cek Data terhitung ganda.")
    for x in S["mentah"]:
        src = f'{x["file"]} | {x["sheet"]} baris {x["baris"]}'
        if x["hidden"]:
            if x["qty"]: w("Data tersembunyi", f'{x["model"]} - {x["komp"]} ({x["mesin"]}) hasil {x["qty"]:g}, tidak dihitung.', src)
            continue
        if x["qty_ada"] and not x["qty"]:
            if x.get("teks_h"): w("Hasil bukan angka", f'{x["model"]} - {x["komp"]}: "{x["teks_h"]}", dianggap tidak jalan.', src)
            continue
        if not x["model"]: w("Model kosong", f'{x["komp"]} hasil {x["qty"]:g}, tidak dihitung.', src); continue
        if x["tgl"] is None: w("Tanggal", f'Tanggal tidak terbaca: {x["model"]} - {x["komp"]}. Tetap dihitung.', src)
        elif x["tgl"].strftime("%Y-%m") != bulan: luar[(x["file"], x["tgl"])] += 1; continue
        S["data"].append(x)
    for (f, t), n in luar.items(): w("Tanggal", f"{t:%d/%m/%Y} di luar bulan {bulan}: {n} baris tidak dihitung.", f)
    # kelengkapan daily
    th, bl = map(int, bulan.split("-")); ada = collections.defaultdict(set)
    for x in S["mentah"]:
        if x["tgl"] and x["tgl"].strftime("%Y-%m") == bulan: ada[x["ged"]].add(x["tgl"].day)
    hari = [d for d in range(1, calendar.monthrange(th, bl)[1] + 1) if dt.date(th, bl, d).weekday() < 6]
    S["ada"], S["hari"] = ada, sorted(set(hari) | {d for v in ada.values() for d in v}); S["kurang"] = {}
    for g in GEDUNG:
        k = [d for d in hari if d not in ada[g]]; S["kurang"][g] = k
        if k: w("Kelengkapan", f"Gedung {g} belum ada daily tanggal {', '.join(map(str, k))}.")
    if not lpd or rep is None: return S
    # kamus nama
    P = {}; T = collections.OrderedDict()
    for j, m, n, p in PADANAN_BAWAAN: P[kunci(j, m, n)] = [teks(q) for q in p.split(";")]
    for r in kamus:
        k = kunci(r["jenis"], r["model"], r["nama"]); T[k] = r
        P[k] = [teks(q) for q in r["padanan"].split(";") if teks(q)] if r["ok"] == "OK" else []
    S["P"], S["T"] = P, T; petakan_lpd(S); S["baru"] = []; S["butuh"] = []; S["dilewati"] = []
    for m in list(S["perlu"]):
        if m in pustaka:
            p = pustaka[m]; rep.tambah_blok(m, [tuple(c) for c in p["komp"]], p.get("ie")); S["m2blok"][m] = m; S["baru"].append(m)
        elif m in lewati:
            rf = rep.ref.get(S["m2dc"].get(m)); S["dilewati"].append(m)
            if rf: S["m2blok"][m] = rf; w("PFC belum ada", f"{m} dilewati. Sementara tetap memakai blok {rf} seperti di report acuan.")
            else: w("PFC belum ada", f"{m} dilewati. Qty tercatat, tetapi belum ikut dihitung di rasio.")
        else: S["butuh"].append(m)
    S["butuh"].sort(key=lambda m: -lpd[m]); S["tanya"] = []; S["tunda"] = []
    for k, v in cocokkan(S).items():
        ks = "|".join(k)
        if ks in tunda: S["tunda"].append(v); w("Nama belum dikonfirmasi", f'{v["nama"]} {v["model"]}: tidak dihitung, komponennya bisa tertulis Manual.', v["contoh"])
        else: S["tanya"].append(v)
    for m, c in S["tak_lpd"].items(): w("Model tidak ada di LPD", f"{m} jalan di daily, tetapi tidak ada di LPD bulan ini.", c)
    return S

def petakan_lpd(S):
    """Tiap model LPD -> baris di Data Cutting dan blok komponen di sheet bulan."""
    R, P = S["rep"], S["P"]; S["m2dc"], S["m2blok"], S["perlu"] = {}, {}, []; pakai = set()
    for m in S["lpd"]:
        al = P.get(kunci("MODEL LPD", "", m)) or [m]; dc = sama_model(al[0], [x for x in R.baris if x not in pakai])
        if dc: S["m2dc"][m] = dc; pakai.add(dc)
        b = sama_model(m, R.blok) or sama_model(al[0], R.blok)
        if not b and dc in R.ref and urai_model(m)[2] == {"REG"}: b = R.ref[dc]        # nama beda, blok sudah dirujuk report
        if b: S["m2blok"][m] = b
        else: S["perlu"].append(m)

def cocokkan(S):
    """Cocokkan daily ke model & komponen. Mengembalikan daftar nama yang belum dikenal."""
    R, P = S["rep"], S["P"]; tanya = collections.OrderedDict(); memo = {}; S["tak_lpd"] = {}; S["tak_cocok"] = collections.defaultdict(set)
    S["tanda"] = collections.defaultdict(lambda: collections.defaultdict(list)); dikenal = list(R.blok) + list(R.baris)
    def t(j, m, n, d, s, c): tanya.setdefault(kunci(j, m, n), dict(jenis=j, model=m, nama=n, daftar=d, saran=s, contoh=c))
    for x in S["data"]:
        src = f'Gedung {x["ged"]} | {x["file"]} | {x["sheet"]} baris {x["baris"]}'; nm = x["model"]
        if nm not in memo:
            k = kunci("MODEL DAILY", "", nm)
            if k in P: memo[nm] = [y for a in P[k] for y in [sama_model(a, S["lpd"])] if y]
            else:
                memo[nm] = cocok_model(nm, S["lpd"])
                if not memo[nm]:
                    d = set(cocok_model(nm, R.baris)); memo[nm] = [m for m, y in S["m2dc"].items() if y in d]
                if not memo[nm]:
                    if cocok_model(nm, dikenal): S["tak_lpd"].setdefault(nm, src)
                    else: t("MODEL DAILY", "", nm, list(S["lpd"]), saran(nm, list(S["lpd"]), urai_model), src)
            if k in P and P[k] and not memo[nm]: S["tak_lpd"].setdefault(nm, src)
        x["hasil"] = []
        for m in memo[nm]:
            b = S["m2blok"].get(m)
            if not b: S["tak_cocok"][m].add(x["komp"]); continue
            daftar = [c["nama"] for c in R.blok[b]["komp"]]; kn = kunci_n("KOMPONEN", x["komp"])
            p = next((P[k] for k in (("KOMPONEN", kunci_m("KOMPONEN", b), kn), ("KOMPONEN", "*", kn)) if k in P), None)
            i = [q for q, c in enumerate(daftar) if c in p] if p else [] if p == [] else cocok_komp(x["komp"], daftar)
            if p == []: continue
            if not i: t("KOMPONEN", b, x["komp"], daftar, saran(x["komp"], daftar, urai_komp), src); S["tak_cocok"][m].add(x["komp"]); continue
            for q in i: S["tanda"][b][q].append(x); x["hasil"].append((m, daftar[q]))
    return tanya

def isi_report(S, keluar):
    R = S["rep"]; S["hasil"] = []
    for p in R.ganti_bulan(S["bulan"]): S["warn"].append(("Report", p, ""))
    aktif = {}
    for m, b in S["m2blok"].items(): aktif.setdefault(b, []).append(m)
    for nm, b in R.blok.items():
        if nm not in aktif: R.isi_actual(nm, [None] * len(b["komp"])); continue
        tanda = []
        for i, c in enumerate(b["komp"]):
            t = S["tanda"][nm].get(i, []); okc = [x for x in t if x["mesin"] in MESIN_OKC]; las = [x for x in t if x["mesin"] == "LASER"]
            a = "OKC" if okc else "Laser" if las else "Manual"; tanda.append(a)
            for m in aktif[nm]:
                S["hasil"].append(dict(model=m, blok=nm, komp=c["nama"], pcs=c["pcs"], dev=c["dev"], a=a, mesin=", ".join(sorted({x["mesin"] for x in t})), ged=", ".join(sorted({x["ged"] for x in t})),
                    tgl=", ".join(d.strftime("%d/%m") for d in sorted({x["tgl"] for x in t if x["tgl"]})), qty=sum(x["qty"] or 0 for x in t) or None,
                    tanpa=any(x["qty"] is None for x in t), sumber="; ".join(sorted({x["file"] for x in t})), lama=c["lama"]))
        R.isi_actual(nm, tanda)
        if R.cek_rumus(nm): S["warn"].append(("Rumus diperbaiki", f"Rumus baris total {nm} tidak mencakup komponennya dengan tepat, sudah dibetulkan di report hasil.", f"Sheet {R.nama_bulan} baris {b['total']}"))
    for m, n in R.dobel: S["warn"].append(("Report", f"{m} tertulis dua kali di Data Cutting. Yang dipakai baris pertama, baris {n} ditandai NOT RUNNING.", ""))
    S["hasil"].sort(key=lambda h: list(S["lpd"]).index(h["model"]))
    S["dc_baru"] = R.isi_lpd(S["m2dc"], S["lpd"], S["m2blok"]); S["rasio"] = R.hitung()
    f = os.path.join(keluar, f'Report_Auto_Cutting_{S["bulan"]}.xlsx'); R.simpan(f); return f

# ===================== FILE PENGECEKAN & PADANAN =====================
HD = PatternFill("solid", fgColor="1F3A5F"); KUN = PatternFill("solid", fgColor="FFF2CC"); HIJ = PatternFill("solid", fgColor="E2F0D9"); BIR = PatternFill("solid", fgColor="DDEBF7"); MER = PatternFill("solid", fgColor="FBE0DD")
def aman(v): return None if v == "" else " " + v if isinstance(v, str) and v.startswith("=") else v
def lembar(wb, nama, kolom, baris, lebar):
    ws = wb.create_sheet(nama)
    for j, k in enumerate(kolom, 1):
        c = ws.cell(1, j, k); c.font = Font(bold=True, color="FFFFFF"); c.fill = HD; c.alignment = Alignment(wrap_text=True, vertical="center"); ws.column_dimensions[get_column_letter(j)].width = lebar[j - 1]
    for i, b in enumerate(baris, 2):
        for j, v in enumerate(b, 1):
            c = ws.cell(i, j, aman(v))
            if isinstance(v, (int, float)): c.number_format = "#,##0"
            if isinstance(v, dt.date): c.number_format = "dd/mm/yyyy"
    ws.freeze_panes = "A2"
    if baris: ws.auto_filter.ref = f"A1:{get_column_letter(len(kolom))}{len(baris) + 1}"
    return ws

def tulis_cek(S, keluar):
    H, R = S["hasil"], S["rep"]; wb = openpyxl.Workbook(); wb.remove(wb.active); n = collections.Counter(h["a"] for h in H)
    ws = wb.create_sheet("Ringkasan"); ws.column_dimensions["A"].width = 60
    for k, l in zip("BCDE", (24, 44, 12, 16)): ws.column_dimensions[k].width = l
    for b in [("Pengecekan report auto cutting", S["bulan"]), (), ("Rasio Dev", S["rasio"][0]), ("Rasio IE", S["rasio"][1]), ("Rasio Actual", S["rasio"][2]), (),
              ("Model di LPD", len(S["lpd"])), ("Total qty LPD", sum(S["lpd"].values())), ("Komponen OKC", n["OKC"]), ("Komponen Laser", n["Laser"]), ("Komponen Manual", n["Manual"]),
              ("Model baru dari PFC / disamakan", len(S["baru"])), ("Peringatan", len(S["warn"])), (), ("File", "Jenis", "Tanggal / sheet", "Baris", "Total qty")]: ws.append(list(b))
    h = ws.max_row; ws["A1"].font = Font(bold=True, size=14)
    for j in range(1, 6): ws.cell(h, j).font = Font(bold=True, color="FFFFFF"); ws.cell(h, j).fill = HD
    for b in S["berkas"]: ws.append([aman(v) for v in b])
    for r in ws.iter_rows(min_row=3, min_col=2):
        for c in r:
            if isinstance(c.value, (int, float)): c.number_format = "0.00%" if c.row in (3, 4, 5) else "#,##0"; c.alignment = Alignment(horizontal="left" if c.column == 2 else "right")
    ws = lembar(wb, "Asal Data", ["Model (LPD)", "Komponen", "Pcs", "Dev", "Actual", "Mesin", "Gedung", "Tanggal", "Qty daily", "File asal", "Actual di report acuan", "Catatan"],
        [[x["model"], x["komp"], x["pcs"], x["dev"], x["a"], x["mesin"], x["ged"], x["tgl"], x["qty"], x["sumber"], x["lama"],
          "; ".join(t for t in ("Gedung E tidak mencatat qty" if x["tanpa"] else "", f'Memakai blok {x["blok"]}' if urai_model(x["blok"]) != urai_model(x["model"]) else "") if t)] for x in H],
        [34, 36, 6, 9, 9, 18, 9, 24, 11, 44, 14, 46])
    for i, x in enumerate(H, 2):
        if x["a"] != "Manual": ws.cell(i, 5).fill = HIJ if x["a"] == "OKC" else BIR
        if x["lama"] and x["lama"] != x["a"]: ws.cell(i, 11).fill = MER
    rows = [[m, q, S["m2dc"].get(m, "(baris baru)"), S["m2blok"].get(m, "(belum ada, tidak dihitung di rasio)"), "; ".join(sorted(S["tak_cocok"].get(m, [])))] for m, q in S["lpd"].items()]
    ws = lembar(wb, "Model LPD", ["Model (LPD)", "Qty", "Baris Data Cutting", "Blok komponen", "Komponen daily belum dikenal"], rows, [36, 12, 36, 40, 50])
    for i, b in enumerate(rows, 2):
        if b[2].startswith("("): ws.cell(i, 1).fill = HIJ
        if b[3].startswith("("): ws.cell(i, 4).fill = MER
    ws = lembar(wb, "Kelengkapan Daily", ["Tanggal"] + ["Gedung " + g for g in GEDUNG], [[f'{d:02d}/{S["bulan"][5:]}'] + ["ada" if d in S["ada"][g] else "" for g in GEDUNG] for d in S["hari"]], [12] + [11] * len(GEDUNG))
    for r in ws.iter_rows(min_row=2, min_col=2):
        for c in r: c.fill = HIJ if c.value else MER
    lembar(wb, "Data Daily", ["Tanggal", "Gedung", "Mesin", "Model di daily", "Komponen di daily", "Qty", "Jadi model", "Jadi komponen", "File", "Sheet", "Baris"],
        [[x["tgl"], x["ged"], x["mesin"], x["model"], x["komp"], x["qty"], "; ".join(sorted({a for a, _ in x["hasil"]})), "; ".join(sorted({b for _, b in x["hasil"]})), x["file"], x["sheet"], x["baris"]] for x in S["data"]],
        [12, 8, 11, 32, 30, 10, 46, 40, 40, 16, 8])
    lembar(wb, "Peringatan", ["Kategori", "Keterangan", "Lokasi"], [list(p) for p in S["warn"]], [24, 100, 70])
    f1 = os.path.join(keluar, f'Cek_Data_{S["bulan"]}.xlsx'); wb.save(f1); return f1

def tulis_padanan(daftar, f):
    wb = openpyxl.Workbook(); wb.remove(wb.active); ur = sorted(daftar, key=lambda r: (r["ok"] in ("OK", "ABAIKAN"), r["jenis"], r["model"], r["nama"]))
    ws = lembar(wb, "PADANAN", ["Jenis", "Model (berlaku untuk M/W/WIDE)", "Nama di file", "Padanan (pisahkan dengan ;)", "Konfirmasi", "Contoh lokasi"], [[r["jenis"], r["model"], r["nama"], r["padanan"], r["ok"], r["contoh"]] for r in ur], [15, 32, 34, 60, 13, 80])
    dv = DataValidation(type="list", formula1='"OK,ABAIKAN"', allow_blank=True); ws.add_data_validation(dv); dv.add(f"E2:E{len(ur) + 200}")
    for i, r in enumerate(ur, 2):
        if r["ok"] not in ("OK", "ABAIKAN"): ws.cell(i, 5).fill = KUN
    wb.save(f); return f
