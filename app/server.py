"""Server web Auto Cutting. Jalankan: python app/server.py"""
import ctypes, gc, hashlib, hmac, io, json, os, re, secrets, sys, threading, time, traceback, uuid, zipfile, datetime as dt
from collections import Counter, defaultdict
from functools import wraps
from flask import Flask, abort, jsonify, request, send_file, send_from_directory, session
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mesin as M

AKAR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def muat_env():
    p = os.path.join(AKAR, "pengaturan.env")
    if os.path.exists(p):
        for b in open(p, encoding="utf-8-sig"):
            b = b.strip()
            if b and not b.startswith("#") and "=" in b:
                k, v = b.split("=", 1); os.environ.setdefault(k.strip(), v.strip())
muat_env()
DATA = os.path.abspath(os.path.join(AKAR, os.environ.get("DATA_DIR") or "data")); os.makedirs(os.path.join(DATA, "bulan"), exist_ok=True)
KUNCI = threading.RLock()                                 # satu proses server, perubahan data bergantian

BERAT = threading.Semaphore(1)                            # file besar dibaca satu per satu supaya memori hemat
def bersihkan():
    gc.collect()
    try: ctypes.CDLL("libc.so.6").malloc_trim(0)
    except OSError: pass                                  # selain Linux tidak perlu

# ---------- simpanan ----------
def baca_json(p, bawaan):
    try:
        with open(p, encoding="utf-8") as f: return json.load(f)
    except FileNotFoundError: return bawaan
def tulis_json(p, d):
    os.makedirs(os.path.dirname(p), exist_ok=True); t = f"{p}.{uuid.uuid4().hex[:6]}.tmp"
    with open(t, "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False)
    os.replace(t, p)
def rahasia(nama, buat):
    p = os.path.join(DATA, nama)
    if not os.path.exists(p):
        with open(p, "w") as f: f.write(buat())
        try: os.chmod(p, 0o600)
        except OSError: pass
    return open(p).read().strip()
SANDI = os.environ.get("APP_PASSWORD") or ""
SANDI_ACAK = not SANDI
if SANDI_ACAK: SANDI = rahasia("password.txt", lambda: secrets.token_urlsafe(9))

F_KAMUS, F_PUSTAKA = os.path.join(DATA, "kamus.json"), os.path.join(DATA, "model_baru.json")
class Bulan:
    def __init__(self, b):
        if not re.fullmatch(r"20\d{2}-(0[1-9]|1[0-2])", b): abort(404)
        self.b = b; self.dir = os.path.join(DATA, "bulan", b); self.f = os.path.join(self.dir, "status.json")
        self.s = baca_json(self.f, dict(file=[], lewati=[], tunda=[], hasil=None))
    def simpan(self): tulis_json(self.f, self.s)
    def p(self, *a): return os.path.join(self.dir, *a)
    def file(self, i): return next((x for x in self.s["file"] if x["id"] == i), None) or abort(404)
    def isi(self, x): return baca_json(self.p("baca", x["id"] + ".json"), None)
def semua_bulan(): return sorted((d for d in os.listdir(os.path.join(DATA, "bulan")) if re.fullmatch(r"20\d{2}-\d{2}", d)), reverse=True)

def acuan(B):
    """Report acuan: yang diunggah di bulan ini, atau hasil terakhir dari bulan sebelumnya. -> (path, ringkasan, keterangan)"""
    r = [x for x in B.s["file"] if x.get("jenis") == "REPORT"]
    if r: return B.p("file", r[-1]["id"] + r[-1]["ext"]), B.isi(r[-1])["acuan"], r[-1]["nama"]
    for b in semua_bulan():
        if b < B.b:
            q = Bulan(b); h = q.s.get("hasil")
            if h and os.path.exists(q.p("hasil", h["report"])):
                c = q.p("hasil", "acuan.json"); d = baca_json(c, None)
                if d is None: d = M.ringkas_report(q.p("hasil", h["report"])); tulis_json(c, d)
                return q.p("hasil", h["report"]), d, f'{h["report"]} (hasil bulan {b} di server)'
    return None, None, None

# ---------- hapus otomatis Excel daily asli (ringkasannya tetap disimpan) ----------
def hari_simpan():
    t = (os.environ.get("HAPUS_DAILY_HARI") or "30").strip()
    if not t.isdigit():
        print(f'HAPUS_DAILY_HARI="{t}" bukan angka, penghapusan otomatis dimatikan.', flush=True); return 0
    return int(t)
SIMPAN_HARI = hari_simpan()                               # 0 = tidak pernah dihapus
def bersihkan_daily(kini=None):
    """Hapus Excel daily asli kalau: bulan sudah lewat SIMPAN_HARI hari, report sudah dibuat,
    file sudah tersimpan selama itu juga, dan ringkasannya ada. Mengembalikan jumlah file terhapus."""
    if not SIMPAN_HARI: return 0
    kini = kini or dt.datetime.now(); jeda = dt.timedelta(days=SIMPAN_HARI); n = 0
    for b in semua_bulan():
        akhir = (dt.datetime(int(b[:4]), int(b[5:]), 1) + dt.timedelta(days=32)).replace(day=1)
        if kini < akhir + jeda: continue
        with KUNCI:
            B = Bulan(b); ubah = False
            if not B.s.get("hasil"): continue
            for x in B.s["file"]:
                if x.get("jenis") not in M.GEDUNG or x.get("asli_dihapus") or kini < dt.datetime.fromisoformat(x["waktu"]) + jeda: continue
                try:
                    if not (B.isi(x) or {}).get("baris"): continue
                    p = B.p("file", x["id"] + x["ext"])
                    if os.path.exists(p): os.remove(p); n += 1
                    x["asli_dihapus"] = True; ubah = True
                except (OSError, ValueError): traceback.print_exc()
            if ubah: B.simpan()
    if n: print(f"{n} file daily asli dihapus otomatis (ringkasannya tetap ada).", flush=True)
    return n
def jaga_kebersihan():
    while True:
        try: bersihkan_daily()
        except Exception: traceback.print_exc()
        time.sleep(12 * 3600)

def sidik(B, path):
    """Tanda input, untuk tahu apakah hasil yang ada masih sesuai."""
    d = [[x["md5"] for x in B.s["file"] if x.get("jenis") not in (None, "PADANAN")], sorted(B.s["lewati"]), sorted(B.s["tunda"]),
         baca_json(F_KAMUS, []), baca_json(F_PUSTAKA, {}), os.path.basename(path or ""), int(os.path.getmtime(path)) if path else 0]
    return hashlib.md5(json.dumps(d, sort_keys=True).encode()).hexdigest()

def analisa(B, penuh=False):
    path, ring, ket = acuan(B); l = [x for x in B.s["file"] if x.get("jenis") == "LPD"]
    lpd = B.isi(l[-1])["lpd"] if l else {}
    daily = [(x["nama"], x["jenis"], B.isi(x)["baris"]) for x in B.s["file"] if x.get("jenis") in M.GEDUNG]
    rep = (M.Report(path) if penuh else M.Acuan(ring)) if path else None
    S = M.siapkan(B.b, lpd, rep, daily, baca_json(F_KAMUS, []), baca_json(F_PUSTAKA, {}), B.s["lewati"], B.s["tunda"])
    if len(l) > 1: S["warn"].append(("File", f'Ada {len(l)} file LPD. Yang dipakai: {l[-1]["nama"]} (diunggah terakhir).', ""))
    S["acuan"], S["acuan_path"], S["lpd_file"] = ket, path, l[-1]["nama"] if l else None
    return S

# ---------- aplikasi ----------
app = Flask(__name__, static_folder=None)
app.config.update(SECRET_KEY=rahasia("kunci_sesi.txt", lambda: secrets.token_hex(32)), MAX_CONTENT_LENGTH=int(os.environ.get("MAX_UPLOAD_MB") or 500) * 1024 * 1024,
    SESSION_COOKIE_NAME="auto_cutting", SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=(os.environ.get("HTTPS") or "").lower() in ("1", "ya", "true"), PERMANENT_SESSION_LIFETIME=dt.timedelta(hours=12))
app.json.sort_keys = False
TANDA = hashlib.sha256(SANDI.encode()).hexdigest()[:16]   # ganti password = semua sesi lama keluar
GAGAL = defaultdict(list)

class Salah(Exception): pass
@app.errorhandler(Salah)
def _salah(e): return jsonify(pesan=str(e)), 400
@app.errorhandler(413)
def _besar(e): return jsonify(pesan=f'File terlalu besar. Batasnya {app.config["MAX_CONTENT_LENGTH"] // 1048576} MB sekali kirim.'), 413
@app.errorhandler(404)
def _404(e): return jsonify(pesan="Data tidak ditemukan. Muat ulang halaman."), 404
@app.errorhandler(500)
def _500(e): return jsonify(pesan="Terjadi kesalahan di server. Detailnya ada di log server."), 500
@app.before_request
def jaga():
    if request.path.startswith("/api/"):
        if request.method != "GET" and request.headers.get("X-Aplikasi") != "auto-cutting": abort(403)
        if request.path != "/api/masuk" and session.get("s") != TANDA: return jsonify(pesan="Silakan masuk dulu."), 401
@app.after_request
def kepala(r):
    r.headers["X-Content-Type-Options"] = "nosniff"; r.headers["Referrer-Policy"] = "same-origin"
    r.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:"
    if request.path.startswith("/api/"): r.headers["Cache-Control"] = "no-store"
    return r

@app.get("/")
def depan(): return send_from_directory(os.path.join(os.path.dirname(os.path.abspath(__file__)), "static"), "index.html", max_age=0)
@app.get("/static/<path:f>")
def statis(f): return send_from_directory(os.path.join(os.path.dirname(os.path.abspath(__file__)), "static"), f, max_age=0)
@app.get("/sehat")
def sehat(): return "ok"

@app.post("/api/masuk")
def masuk():
    ip = request.remote_addr; kini = time.time(); GAGAL[ip] = [t for t in GAGAL[ip] if kini - t < 300]
    if len(GAGAL[ip]) >= 10: raise Salah("Terlalu banyak percobaan. Tunggu 5 menit, lalu coba lagi.")
    if not hmac.compare_digest(str((request.get_json(silent=True) or {}).get("password", "")).encode(), SANDI.encode()):
        GAGAL[ip].append(kini); raise Salah("Password salah.")
    GAGAL.pop(ip, None); session.permanent = True; session["s"] = TANDA; return jsonify(ok=True)
@app.post("/api/keluar")
def keluar(): session.clear(); return jsonify(ok=True)

@app.get("/api/bulan")
def daftar_bulan(): return jsonify([dict(bulan=b, rasio=(Bulan(b).s.get("hasil") or {}).get("rasio")) for b in semua_bulan()])

def tampil(B):
    S = analisa(B); fs = []
    for x in reversed(B.s["file"]): fs.append({k: x.get(k) for k in ("id", "nama", "jenis", "ket", "galat", "waktu", "tgl", "luar", "asli_dihapus")})
    siap = bool(S["lpd"]) and S["rep"] is not None; h = B.s.get("hasil"); R = S["rep"]
    d = dict(bulan=B.b, file=fs, acuan=S["acuan"], lpd=dict(nama=S["lpd_file"], model=len(S["lpd"]), qty=sum(S["lpd"].values())) if S["lpd"] else None,
             simpan_hari=SIMPAN_HARI, gedung=M.GEDUNG, hari=S["hari"], ada={g: sorted(S["ada"][g]) for g in M.GEDUNG}, siap=siap, jumlah_data=len(S["data"]),
             hasil=dict(h, usang=h["sidik"] != sidik(B, S["acuan_path"])) if h else None)
    if siap:
        pus = baca_json(F_PUSTAKA, {}); km = lambda m: [dict(nama=c["nama"], pcs=c["pcs"], dev=c["dev"]) for c in R.blok[m]["komp"]]
        d.update(butuh=[dict(model=m, qty=S["lpd"][m], sementara=R.ref.get(S["m2dc"].get(m))) for m in S["butuh"]],
                 selesai=[dict(model=m, qty=S["lpd"][m], sumber=pus[m]["sumber"], komp=km(m)) for m in S["baru"]],
                 dilewati=[dict(model=m, qty=S["lpd"][m], sementara=S["m2blok"].get(m)) for m in S["dilewati"]],
                 blok=list(R.blok), baris=[x for x in R.baris if x not in S["m2dc"].values() and (M.sama_model(x, R.blok) or R.ref.get(x))],
                 tanya=S["tanya"], tunda=S["tunda"], warn=S["warn"])
    return jsonify(d)
@app.get("/api/bulan/<b>")
def lihat(b):
    with KUNCI: return tampil(Bulan(b))

EXCEL = (".xlsx", ".xlsm")
@app.post("/api/bulan/<b>/unggah")
def unggah(b):
    B = Bulan(b); os.makedirs(B.p("file"), exist_ok=True); baru, tolak = [], []
    def terima(nama, isi):
        nama = re.sub(r"[\x00-\x1f]", "", nama.replace("\\", "/").split("/")[-1])[:180]; ext = os.path.splitext(nama)[1].lower()
        if nama.startswith("~$") or nama.startswith("._"): return
        if ext == ".pdf": tolak.append(f"{nama}: PFC diunggah di langkah Model baru."); return
        if ext not in EXCEL: tolak.append(f"{nama}: simpan ulang sebagai .xlsx." if ext == ".xls" else f"{nama}: jenis file ini tidak dipakai."); return
        h = hashlib.md5(isi).hexdigest()
        with KUNCI:
            q = Bulan(b); sama = next((x for x in q.s["file"] if x["md5"] == h), None)
            if sama: tolak.append(f'{nama}: isinya sama persis dengan {sama["nama"]}.'); return
            i = uuid.uuid4().hex
            with open(q.p("file", i + ext), "wb") as f: f.write(isi)
            q.s["file"].append(dict(id=i, nama=nama, ext=ext, md5=h, jenis=None, waktu=dt.datetime.now().isoformat(timespec="seconds"))); q.simpan()
        baru.append(dict(id=i, nama=nama))
    for f in request.files.getlist("file"):
        if (f.filename or "").lower().endswith(".zip"):
            try:
                with zipfile.ZipFile(f.stream) as z:
                    info = [i for i in z.infolist() if not i.is_dir() and "__MACOSX" not in i.filename]
                    if len(info) > 1000 or sum(i.file_size for i in info) > 2 * 1024 ** 3: tolak.append(f"{f.filename}: ZIP terlalu besar."); continue
                    for i in info: terima(i.filename, z.read(i))
            except (zipfile.BadZipFile, RuntimeError, NotImplementedError): tolak.append(f"{f.filename}: ZIP rusak atau berpassword.")
        else: terima(f.filename or "tanpa nama", f.read())
    return jsonify(baru=baru, tolak=tolak)

@app.post("/api/bulan/<b>/baca/<i>")
def baca(b, i):
    B = Bulan(b); x = B.file(i); p = B.p("file", i + x["ext"]); u = {}
    if not os.path.exists(p): raise Salah("File aslinya sudah tidak ada di server. Unggah ulang kalau perlu dibaca lagi.")
    try:
        with BERAT:
            try: d = M.baca_file(p)
            finally: bersihkan()
        j = d["jenis"]; u["jenis"] = j
        if j == "LPD": u["ket"] = f'{len(d["lpd"])} model'
        elif j == "REPORT": u["ket"] = f'Sheet {d["acuan"]["nama_bulan"]}, {len(d["acuan"]["blok"])} blok model'
        elif j == "PADANAN":
            with KUNCI: n = tambah_kamus([r for r in d["padanan"] if r["ok"] == "ABAIKAN" or (r["ok"] == "OK" and r["padanan"])])
            u["ket"] = f"{n} nama masuk ke kamus"
        else:
            t = sorted({y["tgl"] for y in d["baris"] if y["tgl"]}); u["tgl"] = t; u["ket"] = f'{len(d["baris"])} baris'; u["luar"] = bool(t) and not any(q.startswith(b) for q in t)
        if j != "PADANAN": tulis_json(B.p("baca", i + ".json"), d)
    except Exception as e:
        if not isinstance(e, ValueError): traceback.print_exc()
        u = dict(jenis=None, galat=str(e) if isinstance(e, ValueError) else "File tidak bisa dibuka. Mungkin rusak atau berpassword.")
    with KUNCI:
        B = Bulan(b); B.file(i).update(u); B.simpan()
    return jsonify(u)

@app.delete("/api/bulan/<b>/file/<i>")
def hapus_file(b, i):
    with KUNCI:
        B = Bulan(b); x = B.file(i); B.s["file"].remove(x); B.simpan()
        for p in (B.p("file", i + x["ext"]), B.p("baca", i + ".json")):
            if os.path.exists(p): os.remove(p)
        return tampil(B)

# ---------- model baru ----------
@app.post("/api/bulan/<b>/pfc")
def pfc(b):
    B = Bulan(b); f = request.files.get("file")
    if not f or not (f.filename or "").lower().endswith(".pdf"): raise Salah("Pilih file PDF.")
    t = uuid.uuid4().hex; os.makedirs(B.p("pfc"), exist_ok=True); p = B.p("pfc", t + ".pdf"); f.save(p)
    try: k = M.baca_pfc(p)
    except Exception as e:
        os.remove(p)
        if not isinstance(e, ValueError): traceback.print_exc()
        raise Salah(str(e) if isinstance(e, ValueError) else "PDF tidak bisa dibuka. Mungkin rusak atau berpassword.")
    nama = os.path.basename(f.filename.replace("\\", "/")); tulis_json(B.p("pfc", t + ".json"), dict(nama=nama, komp=k))
    return jsonify(token=t, nama=nama, komp=[dict(nama=a, pcs=n, dev=d, mesin=m) for a, n, d, m in k])

@app.post("/api/bulan/<b>/model")
def model(b):
    q = request.get_json(); aksi, m = q.get("aksi"), q.get("model")
    with KUNCI:
        B = Bulan(b); S = analisa(B); pus = baca_json(F_PUSTAKA, {}); R = S["rep"]
        if R is None or m not in S["lpd"]: raise Salah("Model ini tidak ada di LPD bulan ini. Muat ulang halaman.")
        if aksi == "batal":
            pus.pop(m, None); B.s["lewati"] = [x for x in B.s["lewati"] if x != m]
        elif aksi == "lewati": B.s["lewati"] = sorted({*B.s["lewati"], m})
        elif aksi == "pfc":
            t = str(q.get("token", ""))
            d = baca_json(B.p("pfc", t + ".json"), None) if re.fullmatch(r"[0-9a-f]{32}", t) else None
            if not d: raise Salah("PFC tidak ditemukan. Unggah ulang PDF-nya.")
            for x in [m, *[y for y in q.get("ikut", []) if y in S["butuh"] or y in S["dilewati"]]]:
                pus[x] = dict(komp=[c[:3] for c in d["komp"]], ie=None, sumber="PFC: " + d["nama"]); B.s["lewati"] = [y for y in B.s["lewati"] if y != x]
        elif aksi == "samakan":
            bl = R.blok.get(q.get("dari"))
            if not bl: raise Salah("Pilih model dari daftar.")
            pus[m] = dict(komp=[[c["nama"], c["pcs"] or 2, c["dev"]] for c in bl["komp"]], ie=[c.get("ie") for c in bl["komp"]], sumber="Disamakan dengan " + bl["nama"]); B.s["lewati"] = [x for x in B.s["lewati"] if x != m]
        elif aksi == "beda":
            n = q.get("nama")
            if n not in R.baris: raise Salah("Pilih nama dari daftar.")
            if n in S["m2dc"].values() and S["m2dc"].get(m) != n: raise Salah(f"{n} sudah dipakai model LPD lain. Pakai pilihan samakan.")
            if not (M.sama_model(n, R.blok) or R.ref.get(n)): raise Salah(f"{n} tidak punya blok komponen di report.")
            tambah_kamus([dict(jenis="MODEL LPD", model="", nama=m, padanan=n, ok="OK", contoh="LPD")])
        else: abort(400)
        tulis_json(F_PUSTAKA, pus); B.simpan(); return tampil(B)

# ---------- nama ----------
def tambah_kamus(baru):
    d = {M.kunci(r["jenis"], r["model"], r["nama"]): r for r in baca_json(F_KAMUS, [])}
    for r in baru: d[M.kunci(r["jenis"], r["model"], r["nama"])] = {k: r.get(k, "") for k in ("jenis", "model", "nama", "padanan", "ok", "contoh")}
    tulis_json(F_KAMUS, list(d.values())); return len(baru)
@app.post("/api/bulan/<b>/nama")
def nama(b):
    with KUNCI:
        B = Bulan(b); S = analisa(B); ada = {"|".join(M.kunci(v["jenis"], v["model"], v["nama"])): v for v in S.get("tanya", []) + S.get("tunda", [])}; baru = []
        for r in request.get_json().get("jawaban", []):
            k = "|".join(M.kunci(r["jenis"], r["model"], r["nama"])); v = ada.get(k)
            if not v: continue
            B.s["tunda"] = [x for x in B.s["tunda"] if x != k]
            if r["aksi"] == "nanti": B.s["tunda"].append(k); continue
            p = [x for x in r.get("padanan", []) if x in v["daftar"]] if r["aksi"] == "ok" else []
            if r["aksi"] == "ok" and not p: raise Salah(f'Pilih padanan untuk {v["nama"]} dulu.')
            baru.append(dict(jenis=v["jenis"], model=v["model"], nama=v["nama"], padanan="; ".join(p), ok="OK" if p else "ABAIKAN", contoh=v["contoh"]))
        tambah_kamus(baru); B.simpan(); return tampil(B)
@app.get("/api/kamus")
def kamus(): return jsonify(nama=[dict(r, id="|".join(M.kunci(r["jenis"], r["model"], r["nama"]))) for r in baca_json(F_KAMUS, [])],
                            model=[dict(model=m, sumber=p["sumber"], jumlah=len(p["komp"])) for m, p in baca_json(F_PUSTAKA, {}).items()])
@app.post("/api/kamus/hapus")
def hapus_kamus():
    q = request.get_json()
    with KUNCI:
        if q.get("model"): p = baca_json(F_PUSTAKA, {}); p.pop(q["model"], None); tulis_json(F_PUSTAKA, p)
        else: tulis_json(F_KAMUS, [r for r in baca_json(F_KAMUS, []) if "|".join(M.kunci(r["jenis"], r["model"], r["nama"])) != q.get("id")])
    return kamus()
@app.get("/api/kamus.xlsx")
def unduh_kamus():
    f = io.BytesIO(); M.tulis_padanan(baca_json(F_KAMUS, []), f); f.seek(0); return send_file(f, as_attachment=True, download_name="padanan_nama.xlsx")

# ---------- hasil ----------
@app.post("/api/bulan/<b>/proses")
def proses(b):
    with KUNCI:
        B = Bulan(b); S = analisa(B, penuh=True)
        if not S["lpd"] or S["rep"] is None: raise Salah("LPD atau report acuan belum ada.")
        if S["butuh"] or S["tanya"]: raise Salah("Masih ada model baru atau nama yang belum dijawab.")
        os.makedirs(B.p("hasil"), exist_ok=True); tanda = sidik(B, S["acuan_path"]); f = M.isi_report(S, B.p("hasil")); c = M.tulis_cek(S, B.p("hasil"))
        ring = B.p("hasil", "acuan.json")
        if os.path.exists(ring): os.remove(ring)
        n = Counter(h["a"] for h in S["hasil"])
        B.s["hasil"] = dict(report=os.path.basename(f), cek=os.path.basename(c), rasio=S["rasio"], okc=n["OKC"], laser=n["Laser"], manual=n["Manual"],
            hijau=S["dc_baru"], warn=S["warn"], waktu=dt.datetime.now().isoformat(timespec="seconds"), sidik=tanda)
        B.simpan(); del S; bersihkan(); return tampil(B)
@app.get("/api/bulan/<b>/unduh/<j>")
def unduh(b, j):
    B = Bulan(b); h = B.s.get("hasil")
    if not h or j not in ("report", "cek"): abort(404)
    return send_file(B.p("hasil", h[j]), as_attachment=True, download_name=h[j])

if __name__ == "__main__":
    from waitress import serve
    host, port = os.environ.get("HOST") or "0.0.0.0", int(os.environ.get("PORT") or 8080)
    print(f"Auto Cutting berjalan di http://{'localhost' if host == '0.0.0.0' else host}:{port}\nData disimpan di {DATA}", flush=True)
    if SANDI_ACAK: print(f"Password: {SANDI}   (tersimpan di {os.path.join(DATA, 'password.txt')})", flush=True)
    print(f"Excel daily asli dihapus {SIMPAN_HARI} hari setelah bulan berakhir." if SIMPAN_HARI else "Excel daily asli tidak pernah dihapus otomatis.", flush=True)
    threading.Thread(target=jaga_kebersihan, daemon=True).start()
    serve(app, host=host, port=port, threads=8, channel_timeout=600, max_request_body_size=app.config["MAX_CONTENT_LENGTH"])
