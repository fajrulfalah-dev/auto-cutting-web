"use strict";

/* ===================== alat bantu ===================== */
const $ = (s, e = document) => e.querySelector(s);
const $$ = (s, e = document) => [...e.querySelectorAll(s)];
const app = $("#app");

const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const angka = (n) => Math.round(n).toLocaleString("id-ID");
const persen = (x, d = 2) =>
  (x * 100).toLocaleString("id-ID", { minimumFractionDigits: d, maximumFractionDigits: d }) + "%";
const waktu = (s) =>
  new Date(s).toLocaleString("id-ID", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

const BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober", "November", "Desember"];
const HARI = ["Minggu", "Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu"];
const POLA_BULAN = /^20\d\d-(0[1-9]|1[0-2])$/;
const namaBulan = (b) => BULAN[+b.slice(5) - 1] + " " + b.slice(0, 4);
const bulanPendek = (b) => BULAN[+b.slice(5) - 1].slice(0, 3) + " " + b.slice(2, 4);

const GAMBAR = {
  cek: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
  awas: '<path d="M12 7v6M12 16.8v.2"/><circle cx="12" cy="12" r="9"/>',
  unggah: '<path d="M12 16V5M7.5 9L12 4.5 16.5 9M4 15v4a1.5 1.5 0 001.5 1.5h13A1.5 1.5 0 0020 19v-4"/>',
  unduh: '<path d="M12 4v11M7.5 11l4.5 4.5 4.5-4.5M4 16v3a1.5 1.5 0 001.5 1.5h13A1.5 1.5 0 0020 19v-3"/>',
  mesin: '<path d="M4 20h16M6 20V9l5 3V9l5 3V5h2v15"/>',
  buku: '<path d="M5 4.5h11a3 3 0 013 3v12H8a3 3 0 01-3-3zM5 16.5a3 3 0 013-3h11"/>',
  keluar: '<path d="M10 4H5.5A1.5 1.5 0 004 5.5v13A1.5 1.5 0 005.5 20H10M15 8l4 4-4 4M19 12H9"/>',
  mata: '<path d="M2.5 12C5 7.5 8.3 5.5 12 5.5s7 2 9.5 6.5c-2.5 4.5-5.8 6.5-9.5 6.5S5 16.5 2.5 12z"/><circle cx="12" cy="12" r="3"/>',
  menu: '<path d="M4 6.5h16M4 12h16M4 17.5h16"/>',
  kiri: '<path d="M15 5l-7 7 7 7"/>',
  tanggal: '<path d="M5 6.5h14V20H5zM5 11h14M9 4v4M15 4v4"/>',
  kanan: '<path d="M9 5l7 7-7 7"/>',
};
const ikon = (n, u = 20) =>
  `<svg width="${u}" height="${u}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${GAMBAR[n]}</svg>`;

/** Pola sepatu dengan garis potong: logo, dan kotak unggah (lihat .pola di gaya.css). */
const POLA = "M14 56C9 41 11 24 22 13c9 6 19 5 27-2 7 15 21 24 40 28 14 3 21 10 19 19-31 5-65 4-94-2z";
const pola = (kelas = "") =>
  `<svg class="pola ${kelas}" viewBox="0 0 120 72" fill="none" aria-hidden="true"><path class="garis" d="${POLA}"/><path class="potong" pathLength="100" d="${POLA}"/><circle class="pisau" r="3.4"/></svg>`;

/** Meja potong, penanda sistem sedang bekerja: komponen sepatu [bentuk, x, y] di atas lembar bahan. */
const POTONGAN = [
  [POLA, 14, 20],
  ["M0 8C0 2 6 0 14 0s14 2 14 8l-4 44c0 5-4 8-10 8S4 57 4 52z", 146, 20],
  ["M0 34C0 12 16 0 34 0s34 12 34 34c-10-8-22-11-34-11S10 26 0 34z", 196, 20],
  ["M0 0c14 6 46 6 60 0l6 30c-20 10-52 10-72 0z", 200, 66],
  ["M0 0h62l6 12-6 12H0l8-12z", 196, 118],
  ["M0 20C0 8 12 2 28 4c20 2 30 8 52 6 22-3 44-8 50 8 4 14-12 22-34 20-24-2-36-6-60-2C14 40 0 34 0 20z", 30, 102],
];
const meja = () => `<svg class="meja" viewBox="0 0 300 170" fill="none" aria-hidden="true">
  <g class="lembar"><rect class="bahan" x="10" y="8" width="280" height="154" rx="2"/>${POTONGAN.map(([d, x, y]) => `<g transform="translate(${x} ${y})"><g class="ptg"><path class="isi" d="${d}"/><path class="garis" d="${d}"/><path class="potong" d="${d}"/></g></g>`).join("")}</g>
  <path class="rel" d="M0 3h300M0 167h300"/><g class="portal"><path d="M0 0v170"/><rect class="kaki" x="-7" width="14" height="6"/><rect class="kaki" x="-7" y="164" width="14" height="6"/></g>
  <g class="kepala-potong"><rect x="-8" y="-8" width="16" height="16" rx="2"/><circle r="3"/></g></svg>`;

/* ===================== animasi ===================== */
const tenang = matchMedia("(prefers-reduced-motion: reduce)");
const LEMBUT = "cubic-bezier(.2, .75, .25, 1)";

/** Letak elemen bertanda data-letak sebelum layar digambar ulang. */
const catatLetak = () => new Map($$("[data-letak]", app).map((e) => [e.dataset.letak, { e, r: e.getBoundingClientRect() }]));
const tampak = (r) => r.width > 0 && r.bottom > 0 && r.top < innerHeight;

/** Geser elemen dari letak lamanya ke letak baru. Kartu yang sudah selesai keluar ke kanan. */
function gerakkan(lama, pindah) {
  if (tenang.matches) return;
  for (const e of $$("[data-letak]", app)) {
    const dulu = lama.get(e.dataset.letak)?.r;
    lama.delete(e.dataset.letak);
    const r = e.getBoundingClientRect();
    if (!dulu?.width || !r.width || !(tampak(dulu) || tampak(r))) continue;
    const [x, y] = [dulu.left - r.left, dulu.top - r.top];
    if (Math.abs(x) < 1 && Math.abs(y) < 1) continue;
    const ukuran = e.classList.contains("tanda") ? ` scale(${dulu.width / r.width}, ${dulu.height / r.height})` : "";
    e.animate([{ transform: `translate(${x}px, ${y}px)${ukuran}` }, { transform: "none" }], { duration: 340, easing: LEMBUT });
  }
  if (pindah) return;
  for (const { e, r } of lama.values()) {
    if (!e.matches(".tanya") || !tampak(r)) continue;
    e.inert = true;
    e.classList.add("keluar");
    Object.assign(e.style, { left: r.left + "px", top: r.top + "px", width: r.width + "px", height: r.height + "px" });
    document.body.append(e);
    e.animate([{ opacity: 1 }, { opacity: 0, transform: "translateX(56px)" }], { duration: 260, easing: "ease-in", fill: "forwards" }).onfinish = () => e.remove();
  }
}

/* Menu samping bisa disembunyikan supaya isi memenuhi layar. Pilihannya diingat di browser ini. */
const KUNCI_PENUH = "menu-lepas";
const layarLebar = matchMedia("(min-width: 961px)");
const penuh = () => document.documentElement.classList.contains("penuh");
const teksLipat = () => (penuh() ? "Tampilkan menu" : "Sembunyikan menu");
try {
  document.documentElement.classList.toggle("penuh", localStorage.getItem(KUNCI_PENUH) == "1");
} catch {
  // penyimpanan browser dimatikan: menu selalu mulai dalam keadaan tampil
}

/** Sembunyikan atau tampilkan menu samping. Geserannya diatur di gaya.css (.penuh). */
function lipatMenu() {
  const tombol = $("#lipat");
  const sisi = $(".sisi");
  if (!tombol || !layarLebar.matches) return;
  if ($("#kalenderbulan").matches(":popover-open")) $("#kalenderbulan").hidePopover();
  const lepas = document.documentElement.classList.toggle("penuh");
  if (lepas && sisi.contains(document.activeElement)) tombol.focus();
  tombol.setAttribute("aria-expanded", !lepas);
  tombol.ariaLabel = teksLipat();
  tombol.title = `${teksLipat()} (Ctrl+B)`;
  try {
    localStorage.setItem(KUNCI_PENUH, lepas ? "1" : "0");
  } catch {
    // tidak tersimpan, tetapi tetap berlaku sampai halaman ditutup
  }
}

const lembut = (p) => (p < 0.5 ? 2 * p * p : 1 - (2 - 2 * p) ** 2 / 2);

/** Jalankan meja potong: pisau menyusuri tiap komponen, lalu lembarnya diganti yang baru. Berhenti sendiri kalau dibuang. */
function jalankanMeja(svg) {
  const [PINDAH, LAJU, GANTI] = [240, 0.26, 1100]; // md, satuan per md, md
  const lembar = $(".lembar", svg);
  const portal = $(".portal", svg);
  const pisau = $(".kepala-potong", svg);
  let t = 0;
  const bagian = $$(".ptg", svg).map((g, i) => {
    const garis = $(".potong", g);
    const panjang = garis.getTotalLength();
    const titik = (p) => {
      const q = garis.getPointAtLength(panjang * p);
      return [q.x + POTONGAN[i][1], q.y + POTONGAN[i][2]];
    };
    const b = { g, garis, isi: $(".isi", g), panjang, titik, mulai: t + PINDAH, lama: panjang / LAJU };
    garis.style.strokeDasharray = panjang;
    t = b.mulai + b.lama;
    return b;
  });
  const habis = t + 250;

  const gambarMeja = (w) => {
    const ganti = Math.max(0, (w - habis) / GANTI);
    let letak = bagian[0].titik(0);
    bagian.forEach((b, i) => {
      const p = ganti > 0.5 ? 0 : Math.min(1, Math.max(0, (w - b.mulai) / b.lama));
      const lepas = ganti > 0.5 ? 0 : Math.min(1, Math.max(0, (w - b.mulai - b.lama) / 260));
      b.garis.style.strokeDashoffset = b.panjang * (1 - p);
      b.garis.style.opacity = p ? 1 : 0;
      b.isi.style.opacity = lepas;
      b.g.style.transform = `scale(${1 + 0.07 * Math.sin(Math.PI * lepas)})`;
      if (w >= b.mulai) letak = b.titik(p);
      else if (w >= b.mulai - PINDAH && i) {
        const [a, c] = [bagian[i - 1].titik(1), b.titik(0)];
        const k = lembut((w - b.mulai + PINDAH) / PINDAH);
        letak = [a[0] + (c[0] - a[0]) * k, a[1] + (c[1] - a[1]) * k];
      }
    });
    if (ganti) {
      const [a, c] = [bagian.at(-1).titik(1), bagian[0].titik(0)];
      const k = lembut(Math.min(1, ganti));
      letak = [a[0] + (c[0] - a[0]) * k, a[1] + (c[1] - a[1]) * k];
    }
    // lembar lama keluar ke kiri, lembar baru masuk dari kanan
    const geser = !ganti ? 0 : ganti <= 0.5 ? -310 * (ganti * 2) ** 2 : 310 * (2 - ganti * 2) ** 2;
    lembar.setAttribute("transform", `translate(${geser} 0)`);
    portal.setAttribute("transform", `translate(${letak[0]} 0)`);
    pisau.setAttribute("transform", `translate(${letak[0]} ${letak[1]})`);
  };
  const awal = performance.now();
  const maju = (kini) => {
    if (!svg.isConnected) return;
    gambarMeja(Math.max(0, kini - awal) % (habis + GANTI));
    requestAnimationFrame(maju);
  };
  if (tenang.matches) gambarMeja(bagian[2].mulai);
  else maju(awal);
}

/** Jalankan semua meja potong di dalam elemen, juga penghitung detiknya. */
function hidupkan(e) {
  $$(".meja", e).forEach(jalankanMeja);
  $$("[data-detik]", e).forEach((x) => {
    const awal = Date.now();
    const jam = setInterval(() => {
      if (!x.isConnected) return clearInterval(jam);
      const d = Math.round((Date.now() - awal) / 1000);
      if (d > 2) x.textContent = `Sudah ${d} detik`;
    }, 1000);
  });
}

/** Tirai meja potong di atas isi halaman. Baru muncul kalau pekerjaannya terasa lama. Hasil: fungsi penutupnya. */
function pasangTirai(teks) {
  let tirai = null;
  const jam = setTimeout(() => {
    if (!D) return;
    tirai = document.createElement("div");
    tirai.className = "tirai";
    tirai.role = "status";
    tirai.innerHTML = `${meja()}<h2>${esc(teks)}</h2><p class="redup" data-detik></p>`;
    document.body.append(tirai);
    hidupkan(tirai);
  }, 250);
  return () => {
    clearTimeout(jam);
    if (!tirai) return;
    const t = tirai;
    t.inert = true;
    t.classList.add("pergi");
    setTimeout(() => t.remove(), 220);
  };
}

/** Angka persen naik dari nol ke nilainya. */
function hitungNaik(e) {
  const akhir = +e.dataset.naik;
  const awal = performance.now();
  const langkahAngka = (t) => {
    if (!e.isConnected) return;
    const p = Math.min(1, Math.max(0, (t - awal) / 900));
    e.textContent = persen(akhir * (1 - (1 - p) ** 4));
    if (p < 1) requestAnimationFrame(langkahAngka);
  };
  langkahAngka(awal);
}

/* ===================== keadaan ===================== */
let D = null; // data bulan yang dibuka (dari server)
let K = null; // isi kamus
let daftar = []; // semua bulan beserta rasionya
let langkah = null; // 0..3, "k" untuk kamus, atau "ie" untuk Projection
let tergambar = null; // langkah yang terakhir digambar, untuk animasi
let sibuk = false;
let membuat = false; // report sedang dibuat
let statusLama = null; // status tiap langkah di gambar terakhir, untuk menandai yang baru selesai
let kotakLama = null; // kotak kalender yang terisi di gambar terakhir
let isiLama = ""; // isi panel kanan di gambar terakhir
let maju = null; // kemajuan unggah {i, n, t, tahap}
let tolak = []; // file yang ditolak saat unggah
let jenisFile = ""; // saringan daftar file
const dicentang = new Set(); // id file yang dicentang untuk dihapus
let sel = null; // kotak kalender terpilih {g, h}
let modelPilih = null; // model terpilih di langkah Model baru
let caraIsi = "pfc"; // pfc | samakan | beda
let pratinjau = null; // hasil baca PFC yang belum disimpan
let ubahan = null; // komponen model tersimpan yang sedang disunting {semula, komp}
let pfcNama = null; // PFC yang dibandingkan di langkah Nama {kartu, nama, komp}
let saringNama = ""; // "" | saran | tanpa
let I = null; // model beserta IE-nya, untuk halaman Projection
let ieModel = null; // model terpilih di halaman itu
let ieFile = null; // file IE yang sedang dicocokkan {token, nama, varian, n, hasil}, atau PFC (dev: true)

/* ===================== server ===================== */
let jamKabar = 0;
function kabar(teks, salah) {
  const k = $("#kabar");
  k.textContent = teks;
  k.className = salah ? "salah" : "";
  clearTimeout(jamKabar);
  jamKabar = setTimeout(() => {
    k.classList.add("pergi");
    jamKabar = setTimeout(() => (k.textContent = ""), 200);
  }, salah ? 9000 : 4000);
}

async function api(url, opsi = {}) {
  const headers = { "X-Aplikasi": "auto-cutting" };
  if (opsi.data) {
    headers["Content-Type"] = "application/json";
    opsi = { method: "POST", body: JSON.stringify(opsi.data) };
  }
  let r;
  try {
    r = await fetch("api/" + url, { ...opsi, headers });
  } catch {
    throw Error("Server tidak bisa dihubungi. Cek jaringan, lalu coba lagi.");
  }
  const j = await r.json().catch(() => ({}));
  if (r.status == 401 && url != "masuk") {
    layarMasuk();
    throw Error("Sesi habis. Silakan masuk lagi.");
  }
  if (!r.ok) throw Error(j.pesan || `Permintaan gagal (${r.status}).`);
  return j;
}
const apiBulan = (url = "", opsi) => api(`bulan/${D.bulan}${url}`, opsi);

/**
 * Jalankan satu pekerjaan. Kalau gagal, layar tidak digambar ulang supaya isian tidak hilang.
 * Pekerjaan yang sudah menggambar hasilnya sendiri mengembalikan false.
 * teks: tulisan di tirai meja potong, untuk pekerjaan yang mengganti atau mengisi satu halaman.
 */
async function jalan(kerja, tombol, teks) {
  if (sibuk) return;
  sibuk = true;
  $("#kabar").textContent = "";
  document.body.classList.add("sibuk");
  document.body.classList.toggle("tunggu", !tombol && !teks);
  const tutup = teks ? pasangTirai(teks) : null;
  tombol?.classList.add("memuat");
  try {
    if ((await kerja()) !== false && D) gambar();
  } catch (e) {
    kabar(e.message, true);
  } finally {
    sibuk = false;
    tutup?.();
    document.body.classList.remove("sibuk", "tunggu");
    tombol?.classList.remove("memuat");
  }
}

/** Tombol hapus: tekan pertama minta kepastian, tekan kedua menjalankan. */
function perluYakin(tombol, kerja) {
  const asli = tombol.textContent;
  tombol.onclick = () => {
    if (tombol.classList.contains("yakin")) return jalan(kerja, tombol);
    tombol.classList.add("yakin");
    tombol.textContent = "Yakin hapus?";
    setTimeout(() => {
      tombol.classList.remove("yakin");
      tombol.textContent = asli;
    }, 4000);
  };
}

/* ===================== masuk dan buka bulan ===================== */
const merek = `<div class="merek">${pola()}Auto Cutting Ratio Recap</div>`;

function layarMasuk() {
  D = null;
  tergambar = null;
  membuat = false;
  app.innerHTML = `<main class="gerbang"><form class="masuk"><header>${merek}<p>Report bulanan rasio auto cutting</p></header>
    <div class="isian"><label for="sandi">Password</label>
      <div class="sandi"><input type="password" id="sandi" autocomplete="current-password" aria-describedby="galat" required>
        <button type="button" id="lihatsandi" aria-label="Lihat password" title="Lihat password" aria-pressed="false">${ikon("mata")}</button></div>
      <div class="pesan salah" id="galat" role="alert" hidden></div>
      <button class="u">Masuk</button></div></form></main>`;
  const sandi = $("#sandi");
  sandi.focus();
  sandi.oninput = () => {
    $("#galat").hidden = true;
    sandi.removeAttribute("aria-invalid");
  };
  $("#lihatsandi").onclick = (e) => {
    const lihat = sandi.type == "password";
    sandi.type = lihat ? "text" : "password";
    e.currentTarget.setAttribute("aria-pressed", lihat);
    sandi.focus();
  };
  $("form").onsubmit = async (e) => {
    e.preventDefault();
    const tombol = $("button.u");
    tombol.classList.add("memuat");
    try {
      await api("masuk", { data: { password: sandi.value } });
      await mulai();
    } catch (x) {
      const g = $("#galat");
      if (g) {
        g.textContent = x.message;
        g.hidden = false;
        sandi.setAttribute("aria-invalid", "true");
        sandi.select();
      }
    } finally {
      tombol.classList.remove("memuat");
    }
  };
}

async function mulai() {
  daftar = await api("bulan");
  let b = location.hash.slice(1);
  if (!POLA_BULAN.test(b)) {
    const lalu = new Date();
    lalu.setDate(0);
    b = daftar[0]?.bulan || `${lalu.getFullYear()}-${String(lalu.getMonth() + 1).padStart(2, "0")}`;
  }
  await buka(b);
  gambar();
}

async function buka(b) {
  D = await api("bulan/" + b);
  if (location.hash.slice(1) != b) history.replaceState(null, "", "#" + b);
  langkah = tergambar = pratinjau = ubahan = sel = modelPilih = null;
  I = ieModel = ieFile = statusLama = kotakLama = null;
  tolak = [];
  dicentang.clear();
  jenisFile = saringNama = "";
}

/* ===================== kerangka halaman ===================== */
const langkahBerikut = () => (!D.siap ? 0 : D.butuh.length ? 1 : D.tanya.length ? 2 : 3);

function statusLangkah() {
  const s = D.siap;
  return [
    { n: "File", k: s ? `${D.file.length} file` : D.file.length || D.acuan ? "Belum lengkap" : "Belum ada file", c: s ? "ok" : "awas" },
    { n: "Model baru", k: !s ? "Menunggu file" : D.butuh.length ? `${D.butuh.length} perlu diisi` : "Selesai", c: !s ? "" : D.butuh.length ? "awas" : "ok" },
    { n: "Nama", k: !s ? "Menunggu file" : D.tanya.length ? `${D.tanya.length} perlu dicek` : "Selesai", c: !s ? "" : D.tanya.length ? "awas" : "ok" },
    { n: "Report", k: !D.hasil ? "Belum dibuat" : D.hasil.usang ? "Perlu dibuat ulang" : "Siap diunduh", c: !D.hasil ? "" : D.hasil.usang ? "awas" : "ok" },
  ];
}

const HALAMAN = [
  [htmlFile, pasangFile],
  [htmlModel, pasangModel],
  [htmlNama, pasangNama],
  [htmlReport, pasangReport],
];
const HALAMAN_LAIN = { k: [htmlKamus, pasangKamus], ie: [htmlIe, pasangIe] };

function gambar() {
  langkah ??= langkahBerikut();
  const [html, pasang] = HALAMAN_LAIN[langkah] || HALAMAN[langkah];
  const pindah = tergambar !== langkah;
  const gulir = scrollY;
  const gulirModel = $(".pilihmodel")?.scrollTop;
  const status = statusLangkah();
  const mundur = typeof langkah == "number" && typeof tergambar == "number" && langkah < tergambar;
  const letak = catatLetak();
  if (pindah) kotakLama = null;
  const tanda = '<i class="tanda" data-letak="tanda"></i>';

  app.innerHTML = `<div class="rangka">
    <aside class="sisi" id="sisi"><div class="kepalasisi">${merek}
      <div class="pilihbulan"><span>Bulan report</span>
        <button id="bulan" popovertarget="kalenderbulan" aria-label="Bulan report: ${namaBulan(D.bulan)}. Ganti bulan">${ikon("tanggal", 18)}<b>${namaBulan(D.bulan)}</b>${ikon("kanan", 15)}</button></div></div>
      <p class="hitunglangkah"><b>Langkah</b>${status.filter((x) => x.c == "ok").length} dari ${status.length} selesai</p>
      <nav class="langkah" aria-label="Langkah">
        ${status.map((x, i) => `<button data-l="${i}" class="${x.c}" ${i === langkah ? 'aria-current="step"' : ""}>${i === langkah ? tanda : ""}
          <span class="no ${statusLama && x.c == "ok" && statusLama[i] != "ok" ? "jadi" : ""}">${x.c == "ok" ? ikon("cek", 17) : i + 1}</span><span class="nm">${x.n}</span><small>${x.k}</small></button>`).join("")}
      </nav>
      <div class="bawah">
        <button data-ie title="Projection" aria-label="Projection" ${langkah == "ie" ? 'aria-current="page"' : ""}>${langkah == "ie" ? tanda : ""}${ikon("mesin")}<span>Projection</span></button>
        <button id="kamus" title="Kamus nama" aria-label="Kamus nama" ${langkah == "k" ? 'aria-current="page"' : ""}>${langkah == "k" ? tanda : ""}${ikon("buku")}<span>Kamus nama</span></button>
        <button id="keluar" title="Keluar" aria-label="Keluar">${ikon("keluar")}<span>Keluar</span></button>
      </div>
    </aside>
    <button id="lipat" aria-controls="sisi" aria-expanded="${!penuh()}" aria-label="${teksLipat()}" title="${teksLipat()} (Ctrl+B)">${ikon("menu", 22)}</button>
    <main><div class="isi ${pindah ? "baru-buka" : ""} ${mundur ? "mundur" : ""}">${html()}</div></main></div>
    <div id="kalenderbulan" popover role="dialog" aria-label="Pilih bulan report"></div>`;

  pasangKerangka();
  pasang();
  tergambar = langkah;
  scrollTo(0, pindah ? 0 : gulir);
  if (gulirModel && $(".pilihmodel")) $(".pilihmodel").scrollTop = gulirModel;

  const isi = [langkah, modelPilih, caraIsi, !!pratinjau, !!ubahan, ieModel, ieFile?.token].join("|");
  if (!pindah && isi != isiLama) $(".dua > section")?.classList.add("ganti");
  isiLama = isi;
  statusLama = status.map((x) => x.c);
  kotakLama = new Set(D.gedung.flatMap((g) => D.ada[g].map((h) => g + h)));
  gerakkan(letak, pindah);
  hidupkan(app);
  if (pindah && !tenang.matches) $$("[data-naik]").forEach(hitungNaik);
}

function pasangKerangka() {
  pasangKalenderBulan();
  $("#lipat").onclick = lipatMenu;
  $("#kamus").onclick = () =>
    jalan(async () => {
      K = await api("kamus");
      langkah = "k";
    }, null, "Membuka Kamus nama");
  $$("[data-ie]").forEach((b) => (b.onclick = () => jalan(bukaIe, null, "Membuka Projection")));
  $("#keluar").onclick = async () => {
    try {
      await api("keluar", { method: "POST" });
    } catch {
      // tetap kembali ke layar masuk
    }
    layarMasuk();
  };
  $$("[data-l]").forEach(
    (b) =>
      (b.onclick = () => {
        langkah = +b.dataset.l;
        gambar();
      }),
  );
}

/** Dua belas bulan dalam satu tahun, beserta rasio Actual bulan yang report-nya sudah dibuat. */
function htmlKalenderBulan(tahun) {
  const kini = hariIni().slice(0, 7);
  const kotak = (nama, i) => {
    const b = `${tahun}-${String(i + 1).padStart(2, "0")}`;
    const x = daftar.find((y) => y.bulan == b);
    const ket = x?.rasio ? persen(x.rasio[2], 1) : x || (b == D.bulan && D.file.length) ? "Belum jadi" : "";
    return `<button data-bln="${b}" class="${x?.rasio ? "jadi" : ket ? "ada" : ""} ${b > kini ? "nanti" : ""}" ${b == D.bulan ? 'aria-current="true"' : ""}
      aria-label="${nama} ${tahun}${x?.rasio ? `, rasio Actual ${ket}` : ket ? ", report belum jadi" : ""}">${nama}<small>${ket}</small></button>`;
  };
  return `<div class="tahun"><button class="t" data-tahun="-1" aria-label="Tahun sebelumnya" ${tahun <= 2020 ? "disabled" : ""}>${ikon("kiri", 18)}</button>
      <h2 aria-live="polite">${tahun}</h2><button class="t" data-tahun="1" aria-label="Tahun berikutnya" ${tahun >= 2099 ? "disabled" : ""}>${ikon("kanan", 18)}</button></div>
    <div class="duabelas">${BULAN.map(kotak).join("")}</div>
    <p class="kecil redup">Angka persen adalah rasio Actual dari report yang sudah dibuat.</p>`;
}

/** Kalender pemilih bulan di bawah tombol bulan. Panah keyboard berpindah bulan, juga melewati tahun. */
function pasangKalenderBulan() {
  const kal = $("#kalenderbulan");
  const tombol = $("#bulan");
  let tahun = 0;
  const isi = (t, fokus) => {
    const arah = tahun && Math.sign(t - tahun);
    tahun = t;
    kal.innerHTML = htmlKalenderBulan(tahun);
    if (arah && !tenang.matches)
      $(".duabelas", kal).animate([{ opacity: 0, transform: `translateX(${arah * 28}px)` }, { opacity: 1, transform: "none" }], { duration: 240, easing: LEMBUT });
    $$("[data-tahun]", kal).forEach(
      (b) =>
        (b.onclick = () => {
          isi(tahun + +b.dataset.tahun);
          $(`[data-tahun="${b.dataset.tahun}"]`, kal).focus();
        }),
    );
    $$("[data-bln]", kal).forEach(
      (b) =>
        (b.onclick = () => {
          const pilih = b.dataset.bln;
          kal.hidePopover();
          if (pilih != D.bulan) jalan(() => buka(pilih), null, `Membuka ${namaBulan(pilih)}`);
        }),
    );
    if (fokus) $(`[data-bln="${fokus}"]`, kal)?.focus();
  };
  kal.onbeforetoggle = (e) => {
    if (e.newState != "open") return;
    const r = tombol.getBoundingClientRect();
    kal.style.left = Math.max(12, Math.min(r.left, innerWidth - 352)) + "px";
    kal.style.top = Math.max(12, Math.min(r.bottom + 8, innerHeight - 380)) + "px";
    tahun = 0;
    isi(+D.bulan.slice(0, 4));
  };
  kal.ontoggle = (e) => {
    tombol.setAttribute("aria-expanded", e.newState == "open");
    if (e.newState == "open") $("[aria-current]", kal).focus();
  };
  kal.onkeydown = (e) => {
    const geser = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -3, ArrowDown: 3 }[e.key];
    const b = e.target.dataset.bln;
    if (!geser || !b) return;
    e.preventDefault();
    const n = +b.slice(0, 4) * 12 + +b.slice(5) - 1 + geser;
    const t = Math.floor(n / 12);
    if (t < 2020 || t > 2099) return;
    const tuju = `${t}-${String((n % 12) + 1).padStart(2, "0")}`;
    if (t != tahun) isi(t, tuju);
    else $(`[data-bln="${tuju}"]`, kal).focus();
  };
}

const kepala = (judul, isi, tombol = "") => `<header class="kepala"><div><h1>${judul}</h1><p class="redup">${isi}</p></div>${tombol}</header>`;
const lanjut = (i, teks = "Lanjut") => `<button class="u" data-l="${i}">${teks}${ikon("kanan", 17)}</button>`;
const pesan = (isi, jenis = "") => `<div class="pesan ${jenis}">${ikon(jenis == "ok" ? "cek" : "awas")}<div>${isi}</div></div>`;
const belumSiap = () => pesan("Unggah LPD dan report bulanan terakhir dulu di langkah File.") + `<div>${lanjut(0, "Ke langkah File")}</div>`;

/** Kotak tarik-dan-lepas beserta tombol pilih file. */
function pasangJatuh(kotak, terima) {
  const isian = $("input[type=file]", kotak);
  if (!isian) return;
  $("button", kotak).onclick = () => isian.click();
  isian.onchange = () => terima([...isian.files]);
  kotak.ondragover = (e) => {
    e.preventDefault();
    kotak.classList.add("aktif");
  };
  kotak.ondragleave = (e) => {
    if (!kotak.contains(e.relatedTarget)) kotak.classList.remove("aktif");
  };
  kotak.ondrop = (e) => {
    e.preventDefault();
    kotak.classList.remove("aktif");
    terima([...e.dataTransfer.files]);
  };
}
// file yang meleset dari kotak jangan sampai membuka file itu di browser
for (const n of ["dragover", "drop"]) addEventListener(n, (e) => e.preventDefault());

/** Saring elemen yang punya data-cari sesuai ketikan. */
function pasangCari(isian, elemen, kosong) {
  isian.oninput = () => {
    const q = isian.value.trim().toLowerCase();
    let n = 0;
    for (const e of elemen) if (!(e.hidden = !e.dataset.cari.includes(q))) n++;
    if (kosong) kosong.hidden = n > 0;
  };
}
const cari = (...t) => `data-cari="${esc(t.join(" ").toLowerCase())}"`;

/* ===================== 1. file ===================== */
const JENIS = { LPD: "LPD", REPORT: "Report acuan", PADANAN: "Padanan nama" };
const namaJenis = (x) => JENIS[x.jenis] || "Gedung " + x.jenis;

function rentang(t) {
  if (!t?.length) return "";
  const f = (x) => x.slice(8) + "/" + x.slice(5, 7);
  return t.length > 2 ? `${f(t[0])} – ${f(t.at(-1))}` : t.map(f).join(", ");
}
const isoHari = (h) => `${D.bulan}-${String(h).padStart(2, "0")}`;
function hariIni() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}
/** Hari yang daily-nya sudah seharusnya ada (sampai hari ini). */
const hariLewat = () => D.hari.filter((h) => isoHari(h) <= hariIni());

function htmlFile() {
  const kurang = [!D.lpd && "LPD bulan ini", !D.acuan && "report bulanan terakhir"].filter(Boolean);
  const berisi = D.gedung.filter((g) => D.ada[g].length);
  const bagian = (ok, judul, isi, ket = "") =>
    `<div class="${ok ? "ok" : ""}"><h3>${judul}${ikon(ok ? "cek" : "awas", 18)}</h3><p class="putus">${isi}</p>${ket ? `<p class="kecil redup">${ket}</p>` : ""}</div>`;
  return `${kepala(`File ${namaBulan(D.bulan)}`, "Jenis dan gedung dikenali dari isi file, jadi nama file bebas. Daily boleh diunggah bertahap sepanjang bulan.", D.siap ? lanjut(langkahBerikut()) : "")}
  <div class="syarat">
    ${bagian(D.lpd, "LPD", D.lpd ? esc(D.lpd.nama) : "Belum ada", D.lpd ? `${D.lpd.model} model, ${angka(D.lpd.qty)} pasang` : "")}
    ${bagian(D.acuan, "Report acuan", D.acuan ? esc(D.acuan) : "Belum ada", D.acuan ? "" : "Unggah report bulanan terakhir")}
    ${bagian(berisi.length == D.gedung.length, "Daily", berisi.length ? `${berisi.length} dari ${D.gedung.length} gedung` : "Belum ada", berisi.length ? `Sudah ada: ${berisi.join(", ")}` : "")}
  </div>
  <div class="jatuh ${maju ? "bekerja" : ""}" id="jatuh">${maju ? meja() : pola()}${
    maju
      ? `<h3 data-maju="judul">${teksMaju()}</h3><p class="redup putus" data-maju="nama">${esc(maju.t)}</p><div class="maju"><i style="width:${lebarMaju()}%"></i></div>`
      : `<h3>Tarik file ke sini</h3><p class="redup">LPD, report bulanan, dan daily Gedung ${D.gedung.join(", ")}. Excel (.xlsx) atau satu ZIP.</p>
         <button class="u">Pilih file</button><input type="file" multiple accept=".xlsx,.xlsm,.zip" hidden>`
  }</div>
  ${D.acuan_galat ? pesan(`Report ${namaBulan(D.acuan_galat)} yang tersimpan di server tidak bisa dibuka, kemungkinan karena terenkripsi. Unggah file report ${namaBulan(D.acuan_galat)} di sini untuk dijadikan acuan.`) : ""}
  ${tolak.length ? pesan(tolak.map(esc).join("<br>")) : ""}
  ${kurang.length && D.file.length ? pesan(`Masih perlu: ${kurang.join(" dan ")}.`) : ""}
  ${htmlKalender()}
  ${D.file.length ? htmlDaftarFile() : ""}`;
}

function htmlKalender() {
  const lewat = hariLewat();
  const kotak = (g, h) => {
    const ada = D.ada[g].includes(h);
    const nanti = !ada && isoHari(h) > hariIni();
    const ket = ada ? "ada" : nanti ? "belum waktunya" : "belum ada";
    return `<td><button data-g="${g}" data-h="${h}" class="${ada ? "ada" : nanti ? "nanti" : ""} ${ada && kotakLama && !kotakLama.has(g + h) ? "baru" : ""}" style="--h:${h}" aria-pressed="${sel?.g == g && sel?.h == h}"
      title="Gedung ${g}, ${h} ${namaBulan(D.bulan)}: ${ket}" aria-label="Gedung ${g} tanggal ${h}: ${ket}">${ada ? "✓" : "–"}</button></td>`;
  };
  return `<section class="panel tumpuk"><div class="judul"><h2>Kelengkapan daily</h2>
    <p class="redup">Senin sampai Sabtu. Klik satu kotak untuk melihat filenya. Komponen yang hanya jalan di tanggal kosong akan tertulis Manual.</p></div>
    <div class="gulir"><table class="kal"><thead><tr><th></th>${D.hari.map((h) => `<th>${h}</th>`).join("")}</tr></thead>
    <tbody>${D.gedung.map((g) => `<tr><th>Gedung ${g}<small>${lewat.filter((h) => D.ada[g].includes(h)).length} dari ${lewat.length} hari</small></th>${D.hari.map((h) => kotak(g, h)).join("")}</tr>`).join("")}</tbody></table></div>
    <div id="rinci" aria-live="polite">${htmlRinci()}</div></section>`;
}

function htmlRinci() {
  if (!sel) return "";
  const { g, h } = sel;
  const hari = HARI[new Date(isoHari(h) + "T00:00").getDay()];
  const f = D.file.filter((x) => x.jenis == g && x.tgl?.includes(isoHari(h)));
  return `<div class="rinci"><b>Gedung ${g}, ${hari} ${h} ${namaBulan(D.bulan)}</b>
    ${f.length ? f.map((x) => `<p class="putus">${esc(x.nama)} <span class="redup">(${esc(x.ket)}, diunggah ${waktu(x.waktu)})</span></p>`).join("") : `<p>Belum ada daily untuk tanggal ini.</p>`}</div>`;
}

/** File terunggah, dipisah: yang belum terbaca di atas karena perlu ditindaklanjuti. */
function htmlDaftarFile() {
  const terbaca = D.file.filter((x) => x.jenis);
  const belum = D.file.filter((x) => !x.jenis);
  return (belum.length ? htmlBelumTerbaca(belum) : "") + (terbaca.length ? htmlTerbaca(terbaca) : "");
}

const centang = (x) => `<td><input type="checkbox" data-centang="${x.id}" ${dicentang.has(x.id) ? "checked" : ""} aria-label="Pilih ${esc(x.nama)}"></td>`;
const barPilih = () => `<div class="baris pilihbar"><label><input type="checkbox" data-semua>Pilih semua</label><span class="redup" data-jumlah aria-live="polite"></span>
  ${maju ? `<span data-maju="judul">${teksMaju()}</span>` : ""}
  <span class="baris" ${maju ? "hidden" : ""}><button class="t" data-bacapilih>Baca ulang yang dipilih</button><button class="t" data-hapuspilih>Hapus yang dipilih</button></span></div>`;
const kapan = (x) => `<td class="kecil redup" style="white-space:nowrap">${waktu(x.waktu)}</td>`;
const aksiFile = (x) =>
  `<td class="aksi">${x.asli_dihapus ? "" : `<button class="t" data-baca="${x.id}">${x.jenis || x.galat ? "Baca ulang" : "Baca"}</button>`}<button class="t" data-hapus="${x.id}" aria-label="Hapus ${esc(x.nama)}">Hapus</button></td>`;

function htmlBelumTerbaca(file) {
  const isi = (x) => `<tr data-letak="f${x.id}">${centang(x)}<td class="putus">${esc(x.nama)}</td>
    <td><span class="cap ${x.galat ? "salah" : "awas"}">${x.galat ? "Gagal dibaca" : "Belum dibaca"}</span></td>
    <td class="kecil" ${x.galat ? 'style="color:var(--salah)"' : ""}>${esc(x.galat || "Tekan Baca untuk membacanya.")}</td>${kapan(x)}${aksiFile(x)}</tr>`;
  return `<section class="panel tumpuk" id="belumterbaca"><div class="judul"><h2>Belum terbaca (${file.length})</h2>
    <p class="redup">File ini tersimpan, tetapi datanya belum dipakai di report.</p></div>${barPilih()}
    <div class="gulir"><table class="daftar"><thead><tr><th></th><th>File</th><th>Status</th><th>Sebab</th><th>Diunggah</th><th></th></tr></thead><tbody>${file.map(isi).join("")}</tbody></table></div></section>`;
}

function htmlTerbaca(file) {
  const jumlah = {};
  for (const x of file) jumlah[namaJenis(x)] = (jumlah[namaJenis(x)] || 0) + 1;
  if (!jumlah[jenisFile]) jenisFile = "";
  const chip = (j, teks, n) => `<button data-j="${esc(j)}" aria-pressed="${j == jenisFile}">${esc(teks)} <span>${n}</span></button>`;
  const isi = (x) => `<tr data-letak="f${x.id}" data-jenis="${esc(namaJenis(x))}">${centang(x)}
    <td class="putus">${esc(x.nama)}${x.asli_dihapus ? '<br><span class="kecil redup">Excel asli sudah dihapus, datanya tetap dipakai</span>' : ""}</td>
    <td><span class="cap">${esc(namaJenis(x))}</span></td>
    <td>${rentang(x.tgl)}${x.luar ? ' <span class="cap awas">di luar bulan ini</span>' : ""}</td>
    <td class="redup">${esc(x.ket || "")}</td>${kapan(x)}${aksiFile(x)}</tr>`;
  return `<section class="panel tumpuk" id="terbaca"><div class="judul"><h2>Sudah terbaca (${file.length})</h2>
    ${D.simpan_hari ? `<p class="redup kecil">Excel daily asli dihapus otomatis ${D.simpan_hari} hari setelah bulan berakhir, kalau report-nya sudah dibuat. Datanya tetap tersimpan.</p>` : ""}</div>
    <div class="saring" id="jenis">${chip("", "Semua", file.length)}${Object.entries(jumlah).sort().map(([j, n]) => chip(j, j, n)).join("")}</div>${barPilih()}
    <div class="gulir"><table class="daftar"><thead><tr><th></th><th>File</th><th>Jenis</th><th>Tanggal data</th><th>Isi</th><th>Diunggah</th><th></th></tr></thead><tbody>${file.map(isi).join("")}</tbody></table></div></section>`;
}

function pasangFile() {
  pasangJatuh($("#jatuh"), kirim);
  $$(".kal button").forEach(
    (b) =>
      (b.onclick = () => {
        const sama = sel?.g == b.dataset.g && sel?.h == b.dataset.h;
        sel = sama ? null : { g: b.dataset.g, h: +b.dataset.h };
        $$(".kal button").forEach((x) => x.setAttribute("aria-pressed", x == b && !sama));
        $("#rinci").innerHTML = htmlRinci();
      }),
  );
  const segarkan = $$("#belumterbaca, #terbaca").map(pasangCentang);
  const saring = () => {
    $$("#jenis button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.j == jenisFile));
    $$("[data-jenis]").forEach((r) => (r.hidden = !!jenisFile && r.dataset.jenis != jenisFile));
    segarkan.forEach((f) => f());
  };
  $$("#jenis button").forEach(
    (b) =>
      (b.onclick = () => {
        jenisFile = b.dataset.j;
        saring();
      }),
  );
  saring();
  $$("[data-baca]").forEach(
    (b) =>
      (b.onclick = () =>
        jalan(async () => {
          tolak = [];
          catatDuplikat(await apiBulan("/baca/" + b.dataset.baca, { method: "POST" }));
          D = await apiBulan();
        }, b)),
  );
  $$("[data-hapus]").forEach((b) =>
    perluYakin(b, async () => {
      D = await apiBulan("/file/" + b.dataset.hapus, { method: "DELETE" });
      kabar("File dihapus.");
    }),
  );
}

/** Centang untuk menghapus beberapa file sekaligus di satu bagian. Hasil: fungsi untuk menyegarkannya. */
function pasangCentang(bagian) {
  const kotak = $$("[data-centang]", bagian);
  const semua = $("[data-semua]", bagian);
  const tombol = $("[data-hapuspilih]", bagian);
  const baca = $("[data-bacapilih]", bagian);
  const pilihan = () => kotak.filter((k) => k.checked);
  const segar = () => {
    for (const k of kotak) {
      if (k.closest("tr").hidden) k.checked = false; // yang tidak terlihat jangan ikut terhapus
      dicentang[k.checked ? "add" : "delete"](k.dataset.centang);
    }
    const n = pilihan().length;
    const tampak = kotak.filter((k) => !k.closest("tr").hidden).length;
    semua.checked = n > 0 && n == tampak;
    semua.indeterminate = n > 0 && n < tampak;
    $("[data-jumlah]", bagian).textContent = n ? `${n} dipilih` : "";
    tombol.disabled = baca.disabled = !n;
    tombol.classList.remove("yakin");
    tombol.textContent = "Hapus yang dipilih";
  };
  kotak.forEach((k) => (k.onchange = segar));
  semua.onchange = () => {
    for (const k of kotak) k.checked = semua.checked && !k.closest("tr").hidden;
    segar();
  };
  baca.onclick = () => bacaUlang(pilihan().map((k) => D.file.find((x) => x.id == k.dataset.centang)));
  perluYakin(tombol, async () => {
    const id = pilihan().map((k) => k.dataset.centang);
    try {
      D = await apiBulan("/hapus", { data: { id } });
    } catch (e) {
      if (D) {
        D = await apiBulan(); // sebagian bisa sudah terhapus
        gambar();
      }
      throw e;
    }
    kabar(`${id.length} file dihapus.`);
  });
  return segar;
}

const teksMaju = () => `${maju.tahap == "kirim" ? "Mengirim" : "Membaca"} ${maju.i} dari ${maju.n}`;
/** Saat mengunggah, mengirim mengisi separuh pertama bilah dan membaca separuh kedua. */
const lebarMaju = () => {
  const p = ((maju.i - 0.5) / maju.n) * 100;
  return maju.tahap ? p / 2 + (maju.tahap == "baca" ? 50 : 0) : p;
};

/** Tampilkan kemajuan membaca atau mengirim file. Digambar sekali, lalu diperbarui di tempat supaya bilahnya bergerak halus. */
function tampilMaju(i, n, t, tahap = "") {
  maju = { i, n, t, tahap };
  document.body.classList.remove("tunggu");
  if (langkah !== 0) return;
  const bilah = $("#jatuh .maju i");
  if (!bilah) return gambar();
  $$("[data-maju=judul]").forEach((e) => (e.textContent = teksMaju()));
  $("[data-maju=nama]").textContent = t;
  bilah.style.width = lebarMaju() + "%";
}

/** Baca ulang beberapa file satu per satu. Satu file gagal tidak menghentikan yang lain. */
function bacaUlang(file) {
  const antre = file.filter((x) => !x.asli_dihapus);
  if (maju) return;
  if (!antre.length) return kabar("Excel asli file ini sudah dihapus, jadi tidak bisa dibaca ulang. Datanya tetap dipakai.", true);
  jalan(async () => {
    let terputus = null;
    tolak = [];
    try {
      for (const [i, x] of antre.entries()) {
        tampilMaju(i + 1, antre.length, x.nama);
        try {
          catatDuplikat(await apiBulan("/baca/" + x.id, { method: "POST" }));
        } catch (e) {
          if (!D) throw e; // sesi habis
          terputus = e.message;
        }
      }
    } finally {
      maju = null;
      dicentang.clear();
      if (D) {
        D = await apiBulan();
        gambar();
      }
    }
    const lewat = file.length - antre.length;
    if (terputus) kabar(`Sebagian file belum dibaca. ${terputus}`, true);
    else kabarBaca(antre, lewat ? ` ${lewat} dilewati karena Excel aslinya sudah dihapus.` : "");
    return false;
  });
}

/** Tulis file duplikat yang tidak disimpan ke daftar pesan di bawah kotak unggah. */
function catatDuplikat({ duplikat, diganti }) {
  for (const n of duplikat?.dibuang || []) tolak.push(`${n}: duplikat, datanya sama dengan ${duplikat.asli}. Tidak disimpan.`);
  for (const n of diganti || []) tolak.push(`${n}: versi lama yang tidak bisa dibuka sudah diganti dengan yang baru.`);
}

/** Kabar setelah membaca: berapa yang terbaca dan berapa yang belum. */
function kabarBaca(antre, tambahan = "") {
  const gagal = antre.filter((x) => D.file.some((y) => y.id == x.id && !y.jenis)).length;
  if (gagal) kabar(`${antre.length - gagal} file terbaca, ${gagal} belum terbaca. Lihat bagian Belum terbaca.${tambahan}`, true);
  else if (antre.length) kabar(`${antre.length} file selesai dibaca.${tambahan}`);
}

function kirim(files) {
  if (!files.length || maju) return;
  jalan(async () => {
    const antre = [];
    tolak = [];
    try {
      for (const [i, f] of files.entries()) {
        tampilMaju(i + 1, files.length, f.name, "kirim");
        const isi = new FormData();
        isi.append("file", f);
        const r = await apiBulan("/unggah", { method: "POST", body: isi });
        antre.push(...r.baru);
        tolak.push(...r.tolak);
      }
      for (const [i, x] of antre.entries()) {
        tampilMaju(i + 1, antre.length, x.nama, "baca");
        catatDuplikat(await apiBulan("/baca/" + x.id, { method: "POST" }));
      }
    } finally {
      maju = null;
      if (D) {
        D = await apiBulan();
        daftar = await api("bulan");
        gambar();
      }
    }
    kabarBaca(antre);
    return false;
  });
}
addEventListener("beforeunload", (e) => {
  if (maju) e.preventDefault();
});

/* ===================== 2. model baru ===================== */
const tabelKomponen = (komp) => `<div class="gulir"><table class="daftar"><thead><tr><th class="n">No</th><th>Komponen</th><th class="n">Pcs</th><th>Dev</th></tr></thead>
  <tbody>${komp.map((c, i) => `<tr><td class="n redup">${i + 1}</td><td>${esc(c.nama)}</td><td class="n">${c.pcs}</td><td><span class="cap ${c.dev}">${c.dev || "-"}</span></td></tr>`).join("")}</tbody></table></div>`;

/** Salinan komponen untuk disunting. `asal` = nomor baris semula, supaya IE-nya tidak tertukar. */
const bahanSunting = (komp) => komp.map((c, i) => ({ ...c, asal: i }));

function htmlSunting(komp, denganMesin) {
  const pilih = (c) => ["OKC", "Laser", "Manual", ...(c.dev ? [] : [""])].map((d) => `<option value="${d}" ${d == (c.dev || "") ? "selected" : ""}>${d || "-"}</option>`).join("");
  return `<div class="gulir"><table class="daftar sunting"><thead><tr><th class="n">No</th><th>Komponen</th><th>Pcs</th><th>Dev</th>${denganMesin ? "<th>Mesin di PFC</th>" : ""}<th></th></tr></thead>
  <tbody>${komp.map((c, i) => `<tr data-i="${i}"><td class="n redup">${i + 1}</td>
    <td><input type="text" data-k="nama" value="${esc(c.nama)}" maxlength="100" aria-label="Nama komponen ${i + 1}"></td>
    <td><input type="number" data-k="pcs" value="${esc(c.pcs)}" min="1" max="99" aria-label="Pcs komponen ${i + 1}"></td>
    <td><select data-k="dev" aria-label="Dev komponen ${i + 1}">${pilih(c)}</select></td>
    ${denganMesin ? `<td class="kecil redup">${esc(c.asal == null ? "ditambahkan manual" : c.mesin || "tidak ada tabel mesin")}</td>` : ""}
    <td class="aksi"><button class="t" data-buang aria-label="Hapus komponen ${i + 1}">Hapus</button></td></tr>`).join("")}</tbody></table></div>
  ${komp.length ? "" : `<p class="kosong">Semua komponen dihapus. Tambahkan minimal satu.</p>`}
  <div class="baris"><button id="tambahkomp">Tambah komponen</button><span class="kecil redup">${komp.length} komponen. Perubahan baru berlaku setelah disimpan.</span></div>`;
}

/** Isi tabel sunting. Hanya tabelnya yang digambar ulang, supaya pilihan lain di halaman tidak hilang. */
function pasangSunting(komp, denganMesin) {
  const kotak = $("#sunting");
  const isi = () => {
    kotak.innerHTML = htmlSunting(komp, denganMesin);
    $$("[data-k]", kotak).forEach((e) => (e.oninput = () => (komp[+e.closest("tr").dataset.i][e.dataset.k] = e.value)));
    $$("[data-buang]", kotak).forEach(
      (b) =>
        (b.onclick = () => {
          const i = +b.closest("tr").dataset.i;
          komp.splice(i, 1);
          isi();
          ($$("[data-buang]", kotak)[Math.min(i, komp.length - 1)] || $("#tambahkomp")).focus();
        }),
    );
    $("#tambahkomp").onclick = () => {
      komp.push({ nama: "", pcs: 2, dev: "Manual", asal: null });
      isi();
      $("tr:last-child [data-k=nama]", kotak).focus();
    };
  };
  isi();
}
const kirimanKomponen = (komp) => komp.map(({ nama, pcs, dev, asal }) => ({ nama, pcs, dev, asal }));

function htmlModel() {
  if (!D.siap) return kepala("Model baru", "Model di LPD yang belum punya daftar komponen di report.") + belumSiap();
  const semua = [...D.butuh, ...D.dilewati, ...D.selesai];
  if (!semua.some((x) => x.model == modelPilih)) {
    modelPilih = semua[0]?.model;
    pratinjau = ubahan = null;
  }
  const grup = (judul, isi) =>
    isi.length
      ? `<h3>${judul}</h3>${isi.map((x) => `<button data-m="${esc(x.model)}" aria-pressed="${x.model == modelPilih}"><span>${esc(x.model)}</span><small>${angka(x.qty)}</small></button>`).join("")}`
      : "";
  return `${kepala("Model baru", "Model di LPD yang belum punya daftar komponen di report. Cukup diisi sekali, bulan berikutnya tidak ditanya lagi.", D.butuh.length ? "" : lanjut(langkahBerikut()))}
  ${D.butuh.length ? "" : pesan(`Semua model sudah punya daftar komponen${D.dilewati.length ? ", kecuali yang dilewati" : ""}.`, "ok")}
  ${semua.length ? `<div class="dua"><nav class="panel pilihmodel" aria-label="Daftar model">${grup("Perlu diisi", D.butuh)}${grup("Dilewati", D.dilewati)}${grup("Sudah diisi", D.selesai)}</nav>
    <section class="panel tumpuk">${htmlIsiModel()}</section></div>` : ""}`;
}

function htmlIsiModel() {
  const ada = (l) => l.find((x) => x.model == modelPilih);
  const judul = (x, ket) => `<div><h2>${esc(x.model)}</h2><p class="redup">${angka(x.qty)} pasang${ket}</p></div>`;
  let x = ada(D.selesai);
  if (x && ubahan)
    return `${judul(x, `. ${esc(x.sumber)}`)}<div class="tumpuk" id="sunting"></div>
      <div class="baris"><button class="u" id="simpanubah">Simpan perubahan</button><button id="batalubah">Batal</button></div>`;
  if (x)
    return `${judul(x, `, ${x.komp.length} komponen. ${esc(x.sumber)}`)}${tabelKomponen(x.komp)}
      <div class="baris"><button class="u" id="ubahkomp">Ubah komponen</button><button data-batal>Isi ulang model ini</button></div>`;
  x = ada(D.dilewati);
  if (x)
    return `${judul(x, "")}${pesan(x.sementara ? `Dilewati. Sementara memakai komponen ${esc(x.sementara)}.` : "Dilewati. Qty tercatat, tetapi belum dihitung di rasio.")}<div><button class="u" data-batal>Isi sekarang</button></div>`;
  x = ada(D.butuh);
  if (pratinjau) {
    const lain = D.butuh.filter((y) => y != x);
    return `${judul(x, "")}<div class="baris jarak"><h3 class="putus">${esc(pratinjau.nama)}</h3><span class="kecil redup">Cocokkan dengan PDF-nya. Yang salah bisa langsung diubah atau dihapus.</span></div>
      ${pesanTerlewat(pratinjau)}
      <div class="tumpuk" id="sunting"></div>
      ${lain.length ? `<div class="tumpuk" style="gap:8px" role="group" aria-label="Model lain yang memakai PFC ini"><h3>Model lain yang memakai PFC ini</h3><div class="pilihan">${lain.map((y) => `<label><input type="checkbox" name="ikut" value="${esc(y.model)}">${esc(y.model)}</label>`).join("")}</div></div>` : ""}
      <div class="baris"><button class="u" id="simpanpfc">Simpan komponen</button><button id="ulangpfc">Kembalikan seperti di PFC</button><button id="gantipfc">Pakai PDF lain</button></div>`;
  }
  const opsi = (l) => l.map((y) => `<option value="${esc(y)}">`).join("");
  const isi = {
    pfc: `<div class="jatuh" id="jatuhpfc">${pola()}<h3>Tarik PFC ke sini</h3><p class="redup">Satu file PDF. Komponen, pcs, dan Dev dibaca otomatis.</p><button class="u">Pilih PDF</button><input type="file" accept=".pdf" hidden></div>`,
    samakan: `<form class="tumpuk" data-aksi="samakan" data-kunci="dari"><label><b>Komponennya sama dengan model mana?</b><br><span class="redup">Komponen dan Dev disalin, modelnya tetap terpisah.</span>
      <input type="text" list="opsi" placeholder="Ketik nama model" required style="width:100%;margin-top:8px"></label><datalist id="opsi">${opsi(D.blok)}</datalist><div><button class="u">Samakan</button></div></form>`,
    beda: `<form class="tumpuk" data-aksi="beda" data-kunci="nama"><label><b>Di report tertulis sebagai apa?</b><br><span class="redup">Modelnya sudah ada di report, hanya penulisannya berbeda.</span>
      <input type="text" list="opsi" placeholder="Ketik nama di report" required style="width:100%;margin-top:8px"></label><datalist id="opsi">${opsi(D.baris)}</datalist><div><button class="u">Pakai nama ini</button></div></form>`,
  }[caraIsi];
  const tab = (k, t) => `<button data-cara="${k}" aria-pressed="${k == caraIsi}">${t}</button>`;
  return `${judul(x, "")}<div class="tab">${tab("pfc", "Unggah PFC")}${tab("samakan", "Sama dengan model lain")}${tab("beda", "Beda penulisan")}</div>${isi}
    <div class="baris"><button id="lewati">Lewati dulu</button><span class="kecil redup" style="flex:1 1 220px">${x.sementara ? `Kalau dilewati, sementara memakai komponen ${esc(x.sementara)}.` : "Kalau dilewati, qty tetap tercatat, tetapi belum dihitung di rasio."}</span></div>`;
}

function pasangModel() {
  if (!D.siap) return;
  const ubah = (isi, tombol) =>
    jalan(async () => {
      const m = modelPilih;
      D = await apiBulan("/model", { data: { model: m, ...isi } });
      pratinjau = ubahan = null;
      if (isi.aksi == "batal") return;
      if (isi.aksi == "ubah") return kabar(`Komponen ${m} tersimpan.`);
      modelPilih = D.butuh[0]?.model ?? m;
      kabar(D.butuh.length ? `${m} tersimpan. ${D.butuh.length} model lagi.` : "Semua model selesai.");
    }, tombol);
  const klik = (s, f) => $$(s).forEach((b) => (b.onclick = () => f(b)));

  klik("[data-m]", (b) => {
    if (b.dataset.m != modelPilih) pratinjau = ubahan = null;
    modelPilih = b.dataset.m;
    gambar();
  });
  klik("[data-cara]", (b) => {
    caraIsi = b.dataset.cara;
    gambar();
  });
  klik("[data-batal]", (b) => ubah({ aksi: "batal" }, b));
  klik("#lewati", (b) => ubah({ aksi: "lewati" }, b));
  klik("#simpanpfc", (b) => ubah({ aksi: "pfc", token: pratinjau.token, komp: kirimanKomponen(pratinjau.sunting), ikut: $$("[name=ikut]:checked").map((x) => x.value) }, b));
  klik("#ulangpfc", () => {
    pratinjau.sunting = bahanSunting(pratinjau.komp);
    pasangSunting(pratinjau.sunting, true);
  });
  klik("#ubahkomp", () => {
    const { komp } = D.selesai.find((x) => x.model == modelPilih);
    ubahan = { semula: komp.map((c) => [c.nama, c.pcs, c.dev || ""]), komp: bahanSunting(komp) };
    gambar();
  });
  klik("#batalubah", () => {
    ubahan = null;
    gambar();
  });
  klik("#simpanubah", (b) => ubah({ aksi: "ubah", semula: ubahan.semula, komp: kirimanKomponen(ubahan.komp) }, b));
  if ($("#sunting")) pasangSunting(ubahan ? ubahan.komp : pratinjau.sunting, !ubahan);
  klik("#gantipfc", () => {
    pratinjau = null;
    gambar();
  });
  const form = $("form[data-aksi]");
  if (form)
    form.onsubmit = (e) => {
      e.preventDefault();
      ubah({ aksi: form.dataset.aksi, [form.dataset.kunci]: $("input", form).value.trim() }, $("button", form));
    };
  if ($("#jatuhpfc"))
    pasangJatuh($("#jatuhpfc"), ([f]) => {
      if (!f) return;
      const isi = new FormData();
      isi.append("file", f);
      jalan(async () => {
        pratinjau = await apiBulan("/pfc", { method: "POST", body: isi });
        pratinjau.sunting = bahanSunting(pratinjau.komp);
      }, $("#jatuhpfc button"), "Membaca PFC");
    });
}

/* ===================== 3. nama ===================== */
const daftarSaran = (v) => (v.saran ? v.saran.split("; ") : []);

function kartuNama(v, id) {
  const s = daftarSaran(v);
  const urut = [...v.daftar.filter((x) => s.includes(x)), ...v.daftar.filter((x) => !s.includes(x))];
  return `<article class="panel tanya" data-letak="${esc(kunciKartu(v))}" data-id="${id}" data-saran="${s.length ? "saran" : "tanpa"}">
    <div class="tumpuk" style="align-content:start;gap:10px"><div><p class="kecil redup">Tertulis di daily</p><h2 class="putus">${esc(v.nama)}</h2>
      <p>${v.model ? `Model di daily: <b>${esc(v.model_daily)}</b><br>Dicocokkan ke komponen ${esc(v.model)}` : "Nama model"}</p></div>${v.sebab ? pesan(`${esc(v.sebab)} Kalau modelnya salah, betulkan itu dulu.`) : ""}<p class="kecil redup asal putus">${esc(v.contoh)}</p></div>
    <div class="tumpuk pilihnama" style="gap:12px;align-content:start"><div class="baris jarak"><h3>${s.length ? "Apakah ini maksudnya?" : "Pilih yang dimaksud"}</h3>
      ${urut.length > 8 ? `<input type="search" placeholder="Cari pilihan" aria-label="Cari pilihan" style="width:180px">` : ""}</div>
      <div class="pilihan">${urut.map((x) => `<label ${cari(x)}><input type="checkbox" value="${esc(x)}" ${s.includes(x) ? "checked" : ""}>${esc(x)}</label>`).join("")}</div>
      <div class="baris"><button class="u" data-a="ok">Simpan</button><button data-a="nanti">Nanti</button>${v.model ? `<button data-pfc>Cek dari PFC</button><input type="file" accept=".pdf" data-filepfc hidden><button data-buka>Tambah komponen baru</button>` : ""}<button class="t" data-a="abaikan">${v.model ? "Bukan komponen report, abaikan" : "Abaikan model ini"}</button></div></div>
    ${v.model ? htmlTambahKomponen(v) : ""}${pfcNama?.kartu == kunciKartu(v) ? htmlPfcNama(v) : ""}</article>`;
}
const kunciKartu = (v) => [D.bulan, v.model, v.nama].join("|");

/** Peringatan kalau ada nomor komponen di PFC yang tidak terbaca. */
const pesanTerlewat = (p) => (p.terlewat.length ? pesan(`Komponen nomor ${p.terlewat.join(", ")} di PFC ini tidak terbaca. Cek di PDF-nya, lalu tambahkan sendiri.`) : "");

/** Isi PFC dibandingkan dengan daftar komponen model. Yang sudah ada hanya ditampilkan, tidak diubah. */
function htmlPfcNama(v) {
  const kurang = pfcNama.komp.map((c, i) => ({ ...c, i })).filter((c) => !c.ada);
  const ada = pfcNama.komp.filter((c) => c.ada);
  const dev = (c) => ["", "OKC", "Laser", "Manual"].map((d) => `<option value="${d}" ${d == (c.dev || "") ? "selected" : ""}>${d || "Pilih"}</option>`).join("");
  return `<section class="tumpuk daftarpfc" style="gap:12px">
    <div><h3>${kurang.length ? `${kurang.length} komponen PFC belum ada di ${esc(v.model)}` : `Semua komponen PFC sudah ada di ${esc(v.model)}`}</h3>
      <p class="kecil redup putus">${esc(pfcNama.nama)}. Pastikan PFC ini memang untuk model tersebut. Komponen yang sudah ada tidak diubah.</p></div>
    ${pesanTerlewat(pfcNama)}
    ${kurang.length ? `<div class="gulir"><table class="daftar sunting"><thead><tr><th></th><th>Komponen</th><th>Pcs</th><th>Dev</th><th>Mesin di PFC</th></tr></thead><tbody>${kurang
      .map((c) => `<tr data-i="${c.i}"><td><input type="checkbox" ${c.cocok || !c.mirip ? "checked" : ""} aria-label="Tambahkan ${esc(c.nama)}"></td>
        <td>${esc(c.nama)}${c.mirip ? `<br><span class="kecil redup">Mirip dengan ${esc(c.mirip)}. Centang kalau memang berbeda.</span>` : ""}</td>
        <td><input type="number" data-k="pcs" value="${esc(c.pcs)}" min="1" max="99" aria-label="Pcs ${esc(c.nama)}"></td>
        <td><select data-k="dev" aria-label="Dev ${esc(c.nama)}">${dev(c)}</select></td><td class="kecil redup">${esc(c.mesin || "tidak ada tabel mesin")}</td></tr>`)
      .join("")}</tbody></table></div>` : ""}
    ${ada.length ? `<details><summary>${ikon("kanan", 16)}Sudah ada <span class="cap">${ada.length}</span></summary><ul>${ada.map((c) => `<li>${esc(c.nama)}${c.ada == c.nama ? "" : ` <span class="kecil redup">di daftar: ${esc(c.ada)}</span>`}</li>`).join("")}</ul></details>` : ""}
    <div class="baris">${kurang.length ? `<button class="u" data-lengkapi></button>` : ""}<button data-tutuppfc>${kurang.length ? "Batal" : "Tutup"}</button></div></section>`;
}

/** Isian komponen yang belum terdaftar di modelnya, dibuka lewat tombol Tambah komponen baru. */
const htmlTambahKomponen = (v) => `<form class="tumpuk tambahkomp" style="gap:12px;align-content:start" hidden>
    <div><h3>Tambah komponen ke ${esc(v.model)}</h3><p class="kecil redup">Pakai kalau komponen ini memang belum ada di daftar. Berlaku juga untuk bulan berikutnya.</p></div>
    <label>Nama komponen<input type="text" name="nama" value="${esc(v.nama)}" maxlength="100" required></label>
    <div class="baris"><label>Pcs<input type="number" name="pcs" value="2" min="1" max="99" required></label>
      <label>Projection (Dev)<select name="dev" required><option value="">Pilih mesin</option><option>OKC</option><option>Laser</option><option>Manual</option></select></label></div>
    <div class="baris"><button class="u">Tambahkan</button><button type="button" data-tutup>Batal</button></div></form>`;

function htmlNama() {
  const judul = "Nama belum dikenal";
  if (!D.siap) return kepala(judul, "Penulisan di daily yang berbeda dengan LPD atau report.") + belumSiap();
  const t = D.tanya;
  const bersaran = t.filter((v) => v.saran).length;
  if ((saringNama == "saran" && !bersaran) || (saringNama == "tanpa" && bersaran == t.length)) saringNama = "";
  const chip = (k, teks, n) => (n ? `<button data-s="${k}" aria-pressed="${k == saringNama}">${teks} <span>${n}</span></button>` : "");
  return `${kepala(judul, "Penulisan di daily berbeda dengan LPD atau report. Jawaban disimpan di kamus dan dipakai seterusnya.", t.length ? "" : D.butuh.length ? lanjut(1, "Selesaikan model baru") : lanjut(3))}
  ${t.length ? `<div class="baris jarak"><div class="saring" id="saring">${chip("", "Semua", t.length)}${chip("saran", "Ada saran", bersaran)}${chip("tanpa", "Tanpa saran", t.length - bersaran)}</div>
      ${bersaran > 1 ? `<button id="terima">${ikon("cek", 17)}Terima ${bersaran} saran sekaligus</button>` : ""}</div>${t.map((v, i) => kartuNama(v, i)).join("")}`
    : pesan(`Semua nama sudah dikenali${D.tunda.length ? ", kecuali yang ditunda" : ""}.`, "ok")}
  ${D.tunda.length ? `<div><h2>Ditunda</h2><p class="redup">Belum dihitung, jadi komponennya bisa tertulis Manual.</p></div>${D.tunda.map((v, i) => kartuNama(v, "t" + i)).join("")}` : ""}`;
}

function pasangNama() {
  if (!D.siap) return;
  const jawab = (v, isi) => ({ jenis: v.jenis, model: v.model, nama: v.nama, ...isi });
  const simpan = (jawaban, tombol) =>
    jalan(async () => {
      D = await apiBulan("/nama", { data: { jawaban } });
      kabar(D.tanya.length ? `Tersimpan. ${D.tanya.length} nama lagi.` : "Semua nama selesai.");
    }, tombol);

  $$(".tanya").forEach((k) => {
    const id = k.dataset.id;
    const v = id[0] == "t" ? D.tunda[+id.slice(1)] : D.tanya[+id];
    const terpilih = () => $$(".pilihan input:checked", k).map((x) => x.value);
    const ok = $("[data-a=ok]", k);
    const hitung = () => {
      const n = terpilih().length;
      ok.disabled = !n;
      ok.textContent = n > 1 ? `Simpan ${n} pilihan` : "Simpan";
    };
    $(".pilihan", k).onchange = hitung;
    hitung();
    if ($("[type=search]", k)) pasangCari($("[type=search]", k), $$(".pilihan label", k));
    $$("[data-a]", k).forEach((b) => (b.onclick = () => simpan([jawab(v, { aksi: b.dataset.a, padanan: terpilih() })], b)));

    const form = $(".tambahkomp", k);
    if (!form) return;
    pasangPfcNama(k, v, (komponen, tombol) =>
      jalan(async () => {
        D = await apiBulan("/nama", { data: { jawaban: [jawab(v, { aksi: "lengkapi", komponen })] } });
        pfcNama = null;
        const masih = [...D.tanya, ...D.tunda].some((x) => kunciKartu(x) == kunciKartu(v));
        kabar(`${komponen.length} komponen ditambahkan ke ${v.model}.${masih ? ` Sekarang pilih yang dimaksud ${v.nama}.` : ""}`);
      }, tombol),
    );
    const buka = (ya) => {
      form.hidden = !ya;
      $(".pilihnama", k).hidden = ya;
      (ya ? form.elements.nama : $("[data-buka]", k)).focus();
    };
    $("[data-buka]", k).onclick = () => buka(true);
    $("[data-tutup]", k).onclick = () => buka(false);
    form.onsubmit = (e) => {
      e.preventDefault();
      simpan([jawab(v, { aksi: "tambah", ...komponenBaru(form) })], $("button.u", form));
    };
  });

  const saring = () => {
    $$("#saring button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.s == saringNama));
    $$(".tanya").forEach((k) => (k.hidden = k.dataset.id[0] != "t" && !!saringNama && k.dataset.saran != saringNama));
  };
  $$("#saring button").forEach(
    (b) =>
      (b.onclick = () => {
        saringNama = b.dataset.s;
        saring();
      }),
  );
  saring();
  const terima = $("#terima");
  if (terima)
    terima.onclick = () => simpan(D.tanya.filter((v) => v.saran).map((v) => jawab(v, { aksi: "ok", padanan: daftarSaran(v) })), terima);
}

/** Tombol Cek dari PFC dan daftar hasil perbandingannya di satu kartu. */
function pasangPfcNama(k, v, lengkapi) {
  const isian = $("[data-filepfc]", k);
  const tombol = $("[data-pfc]", k);
  tombol.onclick = () => isian.click();
  isian.onchange = () => {
    const [f] = isian.files;
    isian.value = "";
    if (!f) return;
    const isi = new FormData();
    isi.append("file", f);
    isi.append("model", v.model);
    isi.append("daily", v.nama);
    jalan(async () => {
      const { nama, komp, terlewat } = await apiBulan("/pfc", { method: "POST", body: isi });
      pfcNama = { kartu: kunciKartu(v), nama, komp, terlewat };
    }, tombol, "Membaca PFC");
  };
  const kotak = $(".daftarpfc", k);
  if (!kotak) return;
  $(".pilihnama", k).hidden = true;
  const dipilih = () => $$("tbody tr", kotak).filter((tr) => $("[type=checkbox]", tr).checked);
  const simpan = $("[data-lengkapi]", kotak);
  const hitung = () => {
    if (!simpan) return;
    const n = dipilih().length;
    simpan.disabled = !n;
    simpan.textContent = n ? `Tambahkan ${n} komponen` : "Tambahkan";
  };
  kotak.onchange = (e) => {
    const tr = e.target.closest("tr");
    const c = tr && pfcNama.komp[+tr.dataset.i];
    if (c && e.target.dataset.k) c[e.target.dataset.k] = e.target.value;
    hitung();
  };
  hitung();
  if (simpan)
    simpan.onclick = () =>
      lengkapi(
        dipilih().map((tr) => ({ nama: pfcNama.komp[+tr.dataset.i].nama, pcs: $("[data-k=pcs]", tr).value, dev: $("[data-k=dev]", tr).value })),
        simpan,
      );
  $("[data-tutuppfc]", kotak).onclick = () => {
    pfcNama = null;
    gambar();
  };
}

/* `nama` di jawaban adalah nama di daily, jadi nama komponennya dikirim terpisah. */
const komponenBaru = (form) => ({ komponen: Object.fromEntries(new FormData(form)) });

/* ===================== 4. report ===================== */
function htmlReport() {
  const h = D.hasil;
  const judul = `Report ${namaBulan(D.bulan)}`;
  if (!D.siap) return kepala(judul, "Rasio dan file Excel hasil.") + belumSiap();
  if (membuat)
    return `${kepala(judul, "Jangan tutup halaman ini sampai selesai.")}
      <section class="panel bekerja membuat" role="status">${meja()}<h2>Membuat report</h2><p class="redup">Mencocokkan daily, menghitung rasio, lalu menulis file Excel.</p><p class="kecil redup" data-detik></p></section>`;
  const b = D.butuh.length;
  const t = D.tanya.length;
  const siapBuat = !b && !t && (!h || h.usang);
  const tanpaDaily = D.gedung.filter((g) => !D.ada[g].length);
  const tombol = siapBuat
    ? `<button class="u" id="buat">${h ? "Buat ulang report" : "Buat report"}</button>`
    : h && !h.usang
      ? `<div class="baris"><button id="buat">Buat ulang</button><a class="tombol" href="api/bulan/${D.bulan}/unduh/cek">${ikon("unduh", 18)}Cek data</a><a class="tombol u" href="api/bulan/${D.bulan}/unduh/report">${ikon("unduh", 18)}Unduh report</a></div>`
      : "";
  const sisa = [b && `${b} model baru`, t && `${t} nama`].filter(Boolean).join(" dan ");
  return `${kepala(judul, h ? `Dibuat ${waktu(h.waktu)}` : "Semua data sudah dikumpulkan di sini sebelum report dibuat.", tombol)}
  ${b || t ? pesan(`Sebelum membuat report, selesaikan ${sisa}.`) + `<div>${lanjut(b ? 1 : 2, "Selesaikan sekarang")}</div>` : ""}
  ${siapBuat && h ? pesan("Ada data yang berubah setelah report ini dibuat. Buat ulang supaya hasilnya sesuai.") : ""}
  ${siapBuat && !h && !tanpaDaily.length ? pesan("Semua siap. Tekan Buat report untuk menghitung rasionya.", "ok") : ""}
  ${siapBuat && tanpaDaily.length ? pesan(`Belum ada daily dari Gedung ${tanpaDaily.join(", ")}.`) : ""}
  ${D.dev_kurang ? pesan(`${D.dev_kurang} model punya Projection (Dev) yang kosong, jadi rasio Dev-nya terhitung lebih rendah. Report tetap bisa dibuat. <button class="t" data-ie>Isi Dev</button>`) : ""}
  ${D.ie_kosong ? pesan(`${D.ie_kosong} model belum punya Projection (IE), jadi rasio IE-nya terhitung 0. Report tetap bisa dibuat. <button class="t" data-ie>Isi IE</button>`) : ""}
  ${h ? htmlHasil(h) : ""}${htmlTren()}${htmlCatatan(h && !h.usang ? h.warn : D.warn)}`;
}

function htmlHasil(h) {
  const meter = (nama, x, kelas = "") =>
    `<div class="${kelas}"><p class="redup">${nama}</p><strong data-naik="${x}">${persen(x)}</strong><div class="meter"><i style="width:${Math.min(100, x * 100)}%"></i></div></div>`;
  const lalu = daftar.filter((x) => x.rasio && x.bulan < D.bulan).sort((a, b) => (a.bulan < b.bulan ? 1 : -1))[0];
  const selisih = lalu ? (h.rasio[2] - lalu.rasio[2]) * 100 : 0;
  const poin = Math.abs(selisih).toLocaleString("id-ID", { maximumFractionDigits: 2 });
  const total = h.okc + h.laser + h.manual || 1;
  const bagian = [["OKC", h.okc, "okc"], ["Laser", h.laser, "laser"], ["Manual", h.manual, "man"]].filter((x) => x[1]);
  return `<section class="panel tumpuk" style="gap:26px;${h.usang ? "opacity:.6" : ""}">
    <div class="rasio">${meter("Actual", h.rasio[2], "utama")}${meter("Dev", h.rasio[0])}${meter("IE", h.rasio[1])}</div>
    ${lalu ? `<p>Actual ${poin == "0" ? "sama dengan" : `<b class="${selisih > 0 ? "naik" : "turun"}">${selisih > 0 ? "▲ naik" : "▼ turun"} ${poin} poin</b> dari`} ${namaBulan(lalu.bulan)} <span class="redup">(${persen(lalu.rasio[2])})</span></p>` : ""}
    <div class="tumpuk" style="gap:10px"><h3>${angka(total)} komponen menurut mesin Actual</h3>
      <div class="susun" aria-hidden="true">${bagian.map(([n, x, w]) => `<i class="w-${w}" style="flex:${x}" title="${n}: ${angka(x)} komponen (${persen(x / total, 1)})"></i>`).join("")}</div>
      <div class="legenda">${bagian.map(([n, x, w]) => `<span><i class="w-${w}"></i>${n} <b>${angka(x)}</b> <span class="redup">${persen(x / total, 1)}</span></span>`).join("")}</div></div>
    ${h.hijau.length ? `<p>Model baru di Data Cutting: ${h.hijau.map(esc).join(", ")}</p>` : ""}</section>`;
}

/** Rasio Actual per bulan. Klik satu batang untuk membuka bulan itu. */
function htmlTren() {
  const isi = daftar.filter((x) => x.rasio).sort((a, b) => (a.bulan < b.bulan ? -1 : 1)).slice(-12);
  if (isi.length < 2) return "";
  return `<section class="panel tumpuk"><div class="judul"><h2>Rasio Actual per bulan</h2><p class="redup">Skala 0 sampai 100%. Klik batang untuk membuka bulannya.</p></div>
    <div><div class="tren">${isi.map((x) => `<button data-b="${x.bulan}" ${x.bulan == D.bulan ? 'aria-current="true"' : ""} aria-label="${namaBulan(x.bulan)}: Actual ${persen(x.rasio[2])}"
      title="${namaBulan(x.bulan)}&#10;Actual ${persen(x.rasio[2])}&#10;Dev ${persen(x.rasio[0])}&#10;IE ${persen(x.rasio[1])}"><b>${persen(x.rasio[2], 1)}</b><i style="height:${Math.min(100, x.rasio[2] * 100) * 0.85}%"></i></button>`).join("")}</div>
    <div class="trenbln" aria-hidden="true">${isi.map((x) => `<span>${bulanPendek(x.bulan)}</span>`).join("")}</div></div></section>`;
}

function htmlCatatan(warn) {
  if (!warn.length) return "";
  const grup = {};
  for (const [jenis, isi, lokasi] of warn) (grup[jenis] ??= []).push([isi, lokasi]);
  return `<section class="panel"><div class="judul"><h2>${warn.length} catatan</h2></div>${Object.entries(grup)
    .map(([k, l]) => `<details><summary>${ikon("kanan", 16)}${esc(k)} <span class="cap">${l.length}</span></summary>
      <ul>${l.map(([isi, lokasi]) => `<li class="putus">${esc(isi)}${lokasi ? ` <span class="kecil redup">${esc(lokasi)}</span>` : ""}</li>`).join("")}</ul></details>`)
    .join("")}</section>`;
}

function pasangReport() {
  const b = $("#buat");
  if (b)
    b.onclick = () =>
      jalan(async () => {
        membuat = true;
        gambar();
        try {
          D = await apiBulan("/proses", { method: "POST" });
          daftar = await api("bulan");
          if (langkah === 3) tergambar = null; // putar animasi hasil
          kabar("Report selesai dibuat.");
        } catch (e) {
          membuat = false;
          if (D) gambar();
          throw e;
        }
        membuat = false;
      }, b);
  $$("[data-b]").forEach(
    (x) =>
      (x.onclick = () =>
        x.dataset.b != D.bulan &&
        jalan(async () => {
          await buka(x.dataset.b);
          langkah = 3;
        }, null, `Membuka ${namaBulan(x.dataset.b)}`)),
  );
}

/* ===================== projection (IE) ===================== */
const MESIN = ["OKC", "Laser", "Manual"];
const capMesin = (t) => (t ? `<span class="cap ${t}">${t}</span>` : '<span class="redup">kosong</span>');

async function bukaIe() {
  I = D.siap ? await apiBulan("/ie") : null;
  ieFile = null;
  langkah = "ie";
}

/** Cocokkan file IE yang terbuka dengan satu model. Tanpa model, server memilih dari nama di file. */
async function cocokIe(model) {
  ieFile.hasil = await apiBulan("/ie/cocok", { data: { token: ieFile.token, varian: ieFile.n, model } });
  ieModel = ieFile.hasil.model;
}

function htmlIe() {
  const judul = kepala("Projection", "IE diisi dari file IE. Dev yang kosong diisi dari PFC: pilih modelnya, lalu tekan Isi Dev dari PFC.");
  if (!D.siap) return judul + belumSiap();
  const status = (x) => (!x.terisi ? "Belum ada" : x.terisi < x.jumlah ? `${x.terisi} dari ${x.jumlah}` : "Lengkap");
  const tombol = (x) => `<button data-iemodel="${esc(x.model)}" ${cari(x.model)} aria-pressed="${x.model == ieModel}">${esc(x.model)}<small>${status(x)}</small></button>`;
  const kurangDev = (x) => `<button data-iemodel="${esc(x.model)}" ${cari(x.model)} aria-pressed="${x.model == ieModel}">${esc(x.model)}<small>${x.dev_kosong} kosong</small></button>`;
  const dev = I.model.filter((x) => x.dev_kosong);
  const kelompok = [["Belum ada IE", I.model.filter((x) => !x.terisi)], ["Sudah ada IE", I.model.filter((x) => x.terisi)]];
  return `${judul}
  <div class="jatuh" id="jatuhie">${pola()}<h3>Tarik file IE ke sini</h3><p class="redup">Excel (.xlsx) yang punya kolom MACHINE dan COMPONENT. Satu file untuk satu model.</p>
    <button class="${ieFile ? "" : "u"}">Pilih file IE</button><input type="file" accept=".xlsx,.xlsm" hidden></div>
  <div class="dua"><div class="tumpuk" style="gap:10px"><input type="search" id="cariie" placeholder="Cari model" aria-label="Cari model">
    <div class="panel pilihmodel">${dev.length ? `<h3>Dev belum lengkap (${dev.length})</h3>${dev.map(kurangDev).join("")}` : ""}${kelompok.map(([n, x]) => (x.length ? `<h3>${n} (${x.length})</h3>${x.map(tombol).join("")}` : "")).join("")}<p class="kosong" hidden>Tidak ada yang cocok.</p></div></div>
    <section class="panel tumpuk">${ieFile ? htmlCocokIe() : htmlIeModel()}</section></div>`;
}

function htmlIeModel() {
  const x = I.model.find((m) => m.model == ieModel);
  if (!x) return '<p class="kosong">Unggah file IE, atau pilih model untuk melihat IE-nya.</p>';
  return `<div class="baris jarak"><div><h2>${esc(x.model)}</h2><p class="redup putus">${x.sumber ? `IE dari ${esc(x.sumber)}` : x.terisi ? "IE dari report acuan" : "Belum ada IE"}</p></div>
    ${x.sumber ? '<button class="t" id="hapusie">Hapus IE dari file</button>' : ""}</div>
    ${x.sumber_dev ? `<div class="baris jarak"><p class="redup putus">Dev yang tadinya kosong diisi dari ${esc(x.sumber_dev)}</p><button class="t" id="hapusdev">Hapus Dev dari PFC</button></div>` : ""}
    ${x.dev_kosong ? `${pesan(`${x.dev_kosong} dari ${x.jumlah} komponen belum punya Dev.`)}<div><button class="u" id="isidev">${ikon("unggah", 18)}Isi Dev dari PFC</button><input type="file" id="filedev" accept=".pdf" hidden></div>` : ""}
    <div class="gulir"><table class="daftar"><thead><tr><th>Komponen</th><th>Dev</th><th>IE</th></tr></thead><tbody>${x.komp
      .map((c) => `<tr><td class="putus">${esc(c.nama)}</td><td>${capMesin(c.dev)}</td><td>${capMesin(c.ie)}</td></tr>`)
      .join("")}</tbody></table></div>`;
}

function htmlCocokIe() {
  const { hasil: h, varian, n, dev } = ieFile;
  const [jenis, sumber] = dev ? ["Dev", "PFC"] : ["IE", "file IE"];
  const pilihVarian = varian.length > 1
    ? `<label>Bagian yang dipakai<br><select id="varianie">${varian.map((v, i) => `<option value="${i}" ${i == n ? "selected" : ""}>${esc([v.sheet, v.artikel].filter(Boolean).join(" | "))}</option>`).join("")}</select></label>`
    : "";
  const batal = '<button id="batalie">Batal</button>';
  if (!h.model)
    return `<h2 class="putus">${esc(ieFile.nama)}</h2>${pilihVarian}
      ${pesan(`${h.model_file ? `Model di file ini <b>${esc(h.model_file)}</b>, tidak ada di LPD bulan ini.` : "Nama model tidak tertulis di file ini."} Pilih modelnya di daftar.`)}<div>${batal}</div>`;
  const opsi = (x) => `<option value="">Pilih…</option><optgroup label="Komponen di ${sumber}">${h.baris
    .map((b, i) => `<option value="${i}" ${x.ie[0] === i ? "selected" : ""}>${esc(b.nama)} (${b.tanda})</option>`)
    .join("")}</optgroup><optgroup label="Isi langsung">${MESIN.map((t) => `<option value="=${t}">${t}</option>`).join("")}${dev ? "" : '<option value="=">Kosongkan</option>'}</optgroup>`;
  const baris = (x, i) => `<tr data-baris="${i}"><td><input type="checkbox" ${["sama", "ingat"].includes(x.status) ? "checked" : ""} aria-label="Pakai untuk ${esc(x.nama)}"></td>
    <td class="putus">${esc(x.nama)}</td><td><select aria-label="Komponen ${jenis} untuk ${esc(x.nama)}">${opsi(x)}</select></td>
    <td data-tanda></td>${dev ? "" : `<td>${capMesin(x.kini)}</td>`}</tr>`;
  const bagian = (judul, isi, cek) => {
    const b = h.komp.map((x, i) => [x, i]).filter(([x]) => ["sama", "ingat"].includes(x.status) != cek);
    return b.length
      ? `<div><h3>${judul} (${b.length})</h3><p class="redup">${isi}</p></div>
        <div class="gulir"><table class="daftar cocokie"><thead><tr><th></th><th>Komponen model</th><th>Nama di ${sumber}</th><th>${jenis} baru</th>${dev ? "" : "<th>IE sekarang</th>"}</tr></thead><tbody>${b.map(([x, i]) => baris(x, i)).join("")}</tbody></table></div>`
      : "";
  };
  return `<div><h2>${esc(h.model)}</h2><p class="redup putus">${esc(ieFile.nama)}</p></div>${pilihVarian}
    ${h.beda_model ? pesan(`Model di file ini ${h.model_file ? `<b>${esc(h.model_file)}</b>` : "tidak tertulis"}. Pastikan filenya memang untuk ${esc(h.model)}.`) : ""}
    ${dev ? `<p>Hanya komponen yang Dev-nya kosong yang ditampilkan. Pastikan PFC ini memang untuk ${esc(h.model)}.</p>${pesanTerlewat(ieFile)}` : ""}
    ${bagian("Perlu dicek", "Namanya berbeda atau tidak ditemukan. Centang kalau sudah benar, atau pilih yang lain. Yang tidak dicentang tidak diubah.", true)}
    ${bagian("Sudah cocok", "Namanya sama, atau pernah Anda jawab. Masih bisa diganti.", false)}
    <p class="redup" id="sisaie"></p>
    ${h.lewati.length ? `<details><summary>${ikon("kanan", 16)}${h.lewati.length} proses persiapan tidak dihitung</summary><ul>${h.lewati.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></details>` : ""}
    ${h.ikut.length ? `<div class="baris"><b>Pakai juga untuk</b>${h.ikut.map((x) => `<label class="baris" style="gap:7px"><input type="checkbox" data-ikut="${esc(x.model)}" ${x.pilih ? "checked" : ""}>${esc(x.model)}</label>`).join("")}</div>` : ""}
    <div class="baris"><button class="u" id="simpanie"></button>${batal}</div>`;
}

function pasangIe() {
  if (!D.siap) return;
  pasangJatuh($("#jatuhie"), (files) => {
    if (!files.length) return;
    if (files.length > 1) return kabar("Unggah satu file IE dulu, simpan, lalu file berikutnya.", true);
    jalan(async () => {
      const isi = new FormData();
      isi.append("file", files[0]);
      const sebelum = ieFile;
      try {
        ieFile = { ...(await apiBulan("/ie/baca", { method: "POST", body: isi })), n: 0 };
        await cocokIe();
      } catch (e) {
        ieFile = sebelum;
        throw e;
      }
    }, $("#jatuhie button"), "Membaca file IE");
  });
  pasangCari($("#cariie"), $$("[data-iemodel]"), $(".pilihmodel .kosong"));
  $$("[data-iemodel]").forEach(
    (b) =>
      (b.onclick = () =>
        jalan(async () => {
          if (ieFile?.dev) ieFile = null; // PFC hanya untuk model yang tadi dipilih
          if (ieFile) await cocokIe(b.dataset.iemodel);
          else ieModel = b.dataset.iemodel;
        })),
  );
  if ($("#hapusie"))
    perluYakin($("#hapusie"), async () => {
      I = await apiBulan("/ie/hapus", { data: { model: ieModel } });
      D = await apiBulan();
      kabar("IE dari file dihapus.");
    });
  if ($("#hapusdev"))
    perluYakin($("#hapusdev"), async () => {
      I = await apiBulan("/dev/hapus", { data: { model: ieModel } });
      D = await apiBulan();
      kabar("Dev dari PFC dihapus.");
    });
  if ($("#isidev")) {
    $("#isidev").onclick = () => $("#filedev").click();
    $("#filedev").onchange = (e) => {
      const [f] = e.target.files;
      e.target.value = "";
      if (!f) return;
      const isi = new FormData();
      isi.append("file", f);
      jalan(async () => {
        const { token, nama, terlewat } = await apiBulan("/pfc", { method: "POST", body: isi });
        const hasil = await apiBulan("/dev/cocok", { data: { token, model: ieModel } });
        ieFile = { dev: true, token, nama, terlewat, varian: [], n: 0, hasil };
      }, $("#isidev"), "Membaca PFC");
    };
  }
  if (ieFile) pasangCocokIe();
}

function pasangCocokIe() {
  const { hasil: h } = ieFile;
  $("#batalie").onclick = () => {
    ieFile = null;
    gambar();
  };
  if ($("#varianie"))
    $("#varianie").onchange = (e) => {
      const lama = ieFile.n;
      jalan(async () => {
        ieFile.n = +e.target.value;
        try {
          await cocokIe(h.model || undefined);
        } catch (x) {
          ieFile.n = lama;
          e.target.value = lama;
          throw x;
        }
      });
    };
  if (!h.model) return;
  const semua = $$("[data-baris]").map((tr) => ({ tr, nama: h.komp[+tr.dataset.baris].nama, pakai: $("input", tr), pilih: $("select", tr) }));
  const segar = () => {
    const dipakai = new Set();
    for (const { tr, pakai, pilih } of semua) {
      const v = pilih.value;
      pakai.disabled = !v;
      if (!v) pakai.checked = false;
      $("[data-tanda]", tr).innerHTML = v ? capMesin(v[0] == "=" ? v.slice(1) : h.baris[+v].tanda) : "";
      if (pakai.checked && v[0] != "=") dipakai.add(+v);
    }
    // satu nama di IE bisa memuat beberapa komponen, jadi yang cocok ganda juga dianggap terpakai
    h.komp.forEach((x) => x.status != "mirip" && x.ie.forEach((i) => dipakai.add(i)));
    const sisa = h.baris.filter((_, i) => !dipakai.has(i)).map((b) => b.nama);
    $("#sisaie").textContent = sisa.length && !ieFile.dev ? `Belum terpakai dari file IE: ${sisa.join(", ")}.` : "";
    const n = semua.filter((x) => x.pakai.checked).length;
    $("#simpanie").textContent = `Simpan ${n} komponen`;
    $("#simpanie").disabled = !n;
  };
  for (const x of semua) {
    x.pakai.onchange = segar;
    x.pilih.onchange = () => {
      x.pakai.checked = !!x.pilih.value;
      segar();
    };
  }
  segar();
  $("#simpanie").onclick = () =>
    jalan(async () => {
      const pilihan = semua
        .filter((x) => x.pakai.checked)
        .map(({ nama, pilih: { value: v } }) => (v[0] == "=" ? { nama, tanda: v.slice(1) } : { nama, ie: +v }));
      const ikut = $$("[data-ikut]:checked").map((c) => c.dataset.ikut);
      I = await apiBulan(ieFile.dev ? "/dev/simpan" : "/ie/simpan", { data: { token: ieFile.token, varian: ieFile.n, model: h.model, ikut, pilihan } });
      D = await apiBulan();
      const jenis = ieFile.dev ? "Dev" : "IE";
      ieFile = null;
      kabar(`${jenis} ${[h.model, ...ikut].join(", ")} disimpan.`);
    }, $("#simpanie"));
}

/* ===================== kamus ===================== */
function htmlKamus() {
  const berlaku = (r) => r.model || (r.jenis == "MODEL LPD" ? "nama model di LPD" : "nama model di daily");
  return `${kepala("Kamus nama", "Dipakai untuk semua bulan. Kalau ada yang salah, hapus barisnya, lalu sistem akan menanyakannya lagi.", `<div class="baris"><a class="tombol" href="api/kamus.xlsx">${ikon("unduh", 18)}Unduh Excel</a><button id="kembali">Kembali</button></div>`)}
  <section class="panel tumpuk"><div class="judul baris jarak"><h2>${K.nama.length} nama</h2>${K.nama.length > 5 ? `<input type="search" id="carinama" placeholder="Cari nama atau model" aria-label="Cari nama atau model">` : ""}</div>
    ${K.nama.length ? `<div class="gulir"><table class="daftar" id="tabelnama"><thead><tr><th>Nama di file</th><th>Artinya</th><th>Berlaku di model</th><th></th></tr></thead><tbody>${K.nama
      .map((r) => `<tr ${cari(r.nama, r.padanan, berlaku(r))}><td>${esc(r.nama)}</td><td>${r.ok == "OK" ? esc(r.padanan) : '<span class="cap">diabaikan</span>'}</td><td>${esc(berlaku(r))}</td><td class="aksi"><button class="t" data-idnama="${esc(r.id)}">Hapus</button></td></tr>`)
      .join("")}</tbody></table><p class="kosong" id="takada" hidden>Tidak ada yang cocok.</p></div>` : '<p class="kosong">Belum ada. Terisi sendiri saat Anda menjawab di langkah Nama.</p>'}</section>
  ${K.tambahan.length ? `<section class="panel tumpuk"><div class="judul"><h2>${K.tambahan.length} komponen tambahan</h2><p class="redup">Ditambahkan ke model yang sudah ada di report.</p></div>
    <div class="gulir"><table class="daftar"><thead><tr><th>Model</th><th>Komponen</th><th class="n">Pcs</th><th>Dev</th><th></th></tr></thead><tbody>${K.tambahan
      .map((r, i) => `<tr><td>${esc(r.model)}</td><td>${esc(r.nama)}</td><td class="n">${r.pcs}</td><td><span class="cap ${r.dev}">${r.dev}</span></td><td class="aksi"><button class="t" data-hapuskomp="${i}">Hapus</button></td></tr>`)
      .join("")}</tbody></table></div></section>` : ""}
  <section class="panel tumpuk"><div class="judul"><h2>${K.model.length} model yang komponennya diisi lewat aplikasi</h2></div>
    ${K.model.length ? `<div class="gulir"><table class="daftar"><thead><tr><th>Model</th><th>Sumber</th><th class="n">Komponen</th><th></th></tr></thead><tbody>${K.model
      .map((r) => `<tr><td>${esc(r.model)}</td><td>${esc(r.sumber)}</td><td class="n">${r.jumlah}</td><td class="aksi"><button class="t" data-hapusmodel="${esc(r.model)}">Hapus</button></td></tr>`)
      .join("")}</tbody></table></div>` : '<p class="kosong">Belum ada.</p>'}</section>`;
}

function pasangKamus() {
  const hapus = (data) => async () => {
    K = await api("kamus/hapus", { data });
    D = await apiBulan();
    kabar("Dihapus dari kamus.");
  };
  $$("[data-idnama]").forEach((b) => perluYakin(b, hapus({ id: b.dataset.idnama })));
  $$("[data-hapusmodel]").forEach((b) => perluYakin(b, hapus({ model: b.dataset.hapusmodel })));
  $$("[data-hapuskomp]").forEach((b) => {
    const { model, nama } = K.tambahan[+b.dataset.hapuskomp];
    perluYakin(b, hapus({ model, komponen: nama }));
  });
  if ($("#carinama")) pasangCari($("#carinama"), $$("#tabelnama tbody tr"), $("#takada"));
  $("#kembali").onclick = () => {
    langkah = null;
    gambar();
  };
}

/* ===================== mulai ===================== */
addEventListener("keydown", (e) => {
  if (!(e.ctrlKey || e.metaKey) || e.altKey || e.shiftKey || e.key.toLowerCase() != "b") return;
  if (!$("#lipat") || !layarLebar.matches) return;
  e.preventDefault();
  if (!e.repeat) lipatMenu();
});
addEventListener("hashchange", () => {
  const b = location.hash.slice(1);
  if (D && b != D.bulan) jalan(() => buka(b), null, "Membuka bulan lain");
});
app.innerHTML = `<div class="memuatawal" role="status">${meja()}<h2>Membuka Auto Cutting Ratio Recap</h2></div>`;
hidupkan(app);
mulai().catch((e) => {
  if (!$(".masuk")) app.innerHTML = `<main><div class="isi">${pesan(esc(e.message), "salah")}</div></main>`;
});
