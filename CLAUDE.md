# Auto Cutting (web)

Aplikasi web internal untuk mengisi report bulanan rasio auto cutting pabrik sepatu. Python 3.10+, Flask + waitress, tanpa database (simpanan berupa file JSON dan Excel). Panduan pemasangan dan pemakaian ada di `BACA_DULU.md`.

## Larangan baca

Jangan baca folder `data/` dan file `pengaturan.env` di root proyek (dari `app/`: `../data` dan `../pengaturan.env`). Isinya data pabrik, PFC rahasia, dan password. Untuk melihat daftar pengaturan, baca `pengaturan.contoh.env`.

Menjalankan `app/server.py` membaca `pengaturan.env` dan membuka folder data. Meng-import paket `auto_cutting` tidak menyentuh keduanya. Untuk mencoba aplikasi, pakai `buat_aplikasi(Konfigurasi(data_dir=<folder sementara>, password=...))` seperti di `tests/conftest.py`.

## Aturan bisnis

- **Mesin:** OKC = Comelz, EMMA, GBOS, Winwings. Prioritas Actual: OKC, lalu Laser, sisanya Manual.
- **Tanda x:** pernah jalan sekali di mesin itu = x, berapa pun qty-nya.
- **Daily:** Gedung A, C, D, E, H, formatnya beda-beda. Gedung E Comelz tanpa qty, jadi tercantum = jalan. Sheet tersembunyi = tidak jalan.
- **Dev** model baru diambil dari PFC, setelah itu tetap. Pengguna boleh menyunting komponen model baru (nama, pcs, Dev, tambah, hapus) selama modelnya belum ada di report acuan. Untuk model yang sudah ada di report acuan, pengguna hanya boleh menambah komponen (nama, pcs, Dev) lewat langkah Nama; IE komponen itu kosong.
- **IE** di report acuan tidak diubah, kecuali lewat file IE yang dicocokkan dan disimpan pengguna di halaman Projection. Hanya komponen yang dicentang yang berubah. Nama yang tidak sama persis harus dicek pengguna dulu. Di halaman yang sama, **Dev yang kosong** boleh diisi dari PFC (`dev.json`, `pasang_dev`); Dev yang sudah ada di report acuan tidak pernah diganti.
- **WIDE dan EXTRA WIDE** adalah model terpisah, jangan digabung dengan model reguler.
- **Report asli tidak boleh ditimpa.** Format dan grafiknya harus tetap utuh di report hasil.
- **Tampilan berbahasa Indonesia, tanpa CDN**, karena server bisa tanpa internet. Semua aset harus ada di `app/static/`.

- **Kamus komponen** berlaku per versi model (M, W, WIDE). Jawaban versi lain hanya dipakai kalau komponennya ada di versi itu (`cari_komponen`).

## Struktur

- `app/server.py`: titik masuk (konfigurasi, log, waitress). Semua cara menjalankan memanggil file ini, jadi jangan dipindah.
- `app/auto_cutting/`: paket utama. Selain `web/`, tidak ada yang bergantung pada Flask.
  - `aturan.py`: gedung, mesin OKC, padanan nama bawaan.
  - `nama.py`: normalisasi dan pencocokan nama model dan komponen.
  - `pembaca/`: baca LPD, PFC, daily, padanan, IE. `berkas.py` mengenali jenis file.
  - `report/`: `lembar_xml.py` (edit XML), `bulanan.py` (`Report`), `acuan.py` (`Acuan`).
  - `proses/`: `penyiapan.py` (`siapkan`), `pencocokan.py`, `pengisian.py` (`isi_report`), `ie.py` (`bandingkan_ie`, `pasang_ie`, `pasang_dev`).
  - `keluaran/`: file Cek Data dan ekspor padanan.
  - `penyimpanan.py`, `pembersihan.py`, `konfigurasi.py`, `galat.py`.
  - `layanan.py`: menggabungkan simpanan dan proses untuk satu bulan.
  - `web/`: `buat_aplikasi`, keamanan, dan rute per langkah (`file`, `model`, `kamus`, `ie`, `hasil`).
- `app/static/`: tampilan, JavaScript polos tanpa build (`index.html`, `app.js`, `gaya.css`, `ikon.svg`). Tiap langkah punya pasangan fungsi `html...` (susun tampilan) dan `pasang...` (pasang kejadian). CSP melarang skrip dan `onclick` di dalam HTML.
  Tema tampilannya garis potong: pola sepatu (`pola`) menjadi logo, meja potong (`meja`, `jalankanMeja`) menandai sistem bekerja (kalau lebih dari 0,25 detik, lewat `jalan(kerja, tombol, teks)`), garis putus-putus berarti belum dipotong. Sudut 3–6px, tanpa bayangan dan tanpa bentuk pil. `gambar` menggambar ulang seluruh halaman, jadi elemen yang perlu bergerak ke letak barunya diberi `data-letak` (`gerakkan`), dan kemajuan unggah diperbarui di tempat (`tampilMaju`). Semua animasi harus menghormati `prefers-reduced-motion`. Menu samping bisa disembunyikan dengan tombol garis tiga (`lipatMenu`, kelas `penuh` di `<html>`, diingat di `localStorage`), hanya di layar di atas 960px.
- `tests/`: tes dengan file tiruan dari `contoh.py`.
- `mulai-windows.bat`, `mulai-linux.sh`, `Dockerfile`, `docker-compose.yml`, `auto-cutting.service`: cara menjalankan.

## Perintah pengembang

Pasang `requirements-dev.txt`, lalu dari root: `python -m pytest`, `python -m black app tests`, `python -m ruff check app tests`. Jalankan ketiganya setelah mengubah kode.

## Alur

1. **File:** unggah LPD, daily, dan report acuan. Jenisnya dikenali dari nama dan isi sheet (`kenali`), bukan nama file. Kalau report acuan tidak diunggah, dipakai report hasil bulan sebelumnya di server.
2. **Model baru:** model LPD tanpa blok komponen diisi dari PFC (`baca_pfc`), disamakan dengan model lain, dipetakan ke nama lain di report, atau dilewati.
3. **Nama:** nama model atau komponen daily yang belum dikenal dijawab pengguna dan masuk ke kamus yang berlaku untuk semua bulan. Komponen yang belum terdaftar bisa ditambahkan ke modelnya dari sini (aksi `tambah`), atau beberapa sekaligus dari PFC (aksi `lengkapi`).
4. **Report:** `siapkan` → `isi_report` → `tulis_cek`, menghasilkan `Report_Auto_Cutting_YYYY-MM.xlsx` dan `Cek_Data_YYYY-MM.xlsx`.

Halaman Projection memakai `analisa(..., daily=False)` karena tidak memerlukan daily; membaca daily sebulan adalah bagian yang paling lama.

`siapkan` dipakai dua kali: dengan `Acuan` (ringkasan ringan, untuk tampilan) dan `Report` (file penuh, saat membuat report). `tambah_blok`, `tambah_komponen`, `isi_ie`, dan `isi_dev` di kedua kelas harus tetap sejalan.

## Sumber data

| Sumber | Yang dibaca |
|---|---|
| LPD | Sheet `PO Details`, qty dijumlah per `MODEL NAME` |
| PFC | PDF, halaman `Cutting Die Specification`, mesin di bawah tulisan `Cutt. Machine`, `Cutt Machine`, atau `Cutting Machine`. Judul kotak bisa terpisah (`12` lalu `Collar Lining`) atau menyatu (`12-Collar Lining`). Kalau tidak ada tabel daftar komponen, tiap kotak dibaca sendiri (`pfc_kotak.py`). PDF hasil scan ditolak |
| IE | Excel, sheet terlihat yang punya judul kolom mesin (`MACHINE`/`MESIN`) dan komponen (`COMPONENT`/`KOMPONEN`), posisinya bebas. Mesin persiapan (Skiving, Punching, dan sejenisnya) dilewati. Tiap sheet jadi satu pilihan, misalnya reguler dan leather |
| Daily A | Semua sheet berawalan `COM LAS` |
| Daily C | `COMELZ&LASER` dan sheet berawalan `GBOS`; spasi dan tanda baca diabaikan (`COMELZ LASER`, `G BOS`) |
| Daily D | `COMELZ A`, `COMELZ B`, dan `DATA` (Laser dan OKC selain Comelz). Tanpa isi di `COMELZ A`/`B`, Comelz juga dari `DATA`. Hari tanpa OKC dan Laser tetap diterima |
| Daily E | `COMELZ` dan `LASER` |
| Daily H | `COMELZ`, mesin EMMA dikenali dari kolom B |

Yang juga tidak dihitung: baris tersembunyi, hasil kosong atau 0, dan tanggal di luar bulan report. Baris yang tanggalnya tidak terbaca tetap dihitung, disertai peringatan.

## Report Excel

- Report diedit langsung di XML-nya (kelas `Lembar` dan `Report`, memakai lxml) supaya format dan grafik utuh. **Jangan buka lalu simpan report dengan openpyxl.** openpyxl hanya untuk membaca input dan membuat file Cek Data dan padanan.
- Sheet: sheet bulan (blok komponen per model), `Data Cutting`, `Summary`, `ALL Monthly`. Nama sheet boleh berakhiran, misalnya `Data Cutting-UP` (`sheet_data_cutting`).
- Kolom sheet bulan: C komponen, D pcs, E/F/G Dev, H/I/J IE, K/L/M Actual (urutan OKC/Laser/Manual).
- Model baru ditempatkan menurut abjad (`posisi_abjad`), di sheet bulan (`tambah_blok`) maupun `Data Cutting` (`_urutkan_baru`). Urutan model lama tidak diubah. Kalau baris `Data Cutting` bertambah, `_geser` menyesuaikan rujukannya.
- Hijau di `Data Cutting` hanya untuk model baru bulan ini. `isi_lpd` menghapus hijau dari acuan bulan lain, juga hijau di nama model pada sheet bulan (`_hapus_hijau_blok`).
- Komponen tambahan disisipkan di akhir bloknya. `_sisipkan_baris` menggeser baris di bawahnya beserta rumus, format, gambar, dan rujukan dari `Data Cutting`, `Summary`, `ALL Monthly`.
- `hitung` menulis ulang hasil rumus supaya angka langsung terlihat. Kalau rumus diubah, `hitung` harus ikut diubah.

## Penyimpanan (folder data)

- `kamus.json` (padanan nama), `model_baru.json` (komponen model baru), dan `komponen_tambahan.json` (komponen yang ditambahkan ke model yang sudah ada di report) berlaku untuk semua bulan. Begitu juga `ie.json` (IE per blok, sekaligus ingatan padanan nama IE) dan `dev.json` (Dev dari PFC untuk yang kosong, bentuknya sama).
- `app/kamus_awal.json`: salinan kamus yang ikut di repo. `server.py` memakainya hanya kalau folder data belum punya `kamus.json` (`isi_kamus_awal`).
- `bulan/YYYY-MM/`: `status.json`, `file/` (unggahan asli dengan nama aslinya: `LPD/`, `Report acuan/`, `Daily/Gedung A/` dan seterusnya, `Belum terbaca/`; lokasinya lewat `path_asli`), `baca/` (hasil baca), `pfc/`, `ie/`, `hasil/`.
- Perubahan data dilakukan di dalam `Penyimpanan.kunci`, dan JSON ditulis lewat `tulis_json` (atomik). Hanya boleh satu proses server per folder data.
- Duplikat tidak disimpan (`_buang_duplikat` di `web/file.py`): isi file sama, atau data LPD/daily hasil bacanya sama. File bernama sama dengan data berbeda tetap disimpan. PFC disimpan dengan nama aslinya; hasil bacanya bernama md5 isinya.
- Excel daily asli dihapus otomatis sesuai `HAPUS_DAILY_HARI`; hasil bacanya tetap disimpan.

## Kebiasaan kode

- Nama fungsi, variabel, dan pesan memakai bahasa Indonesia. Format mengikuti black (110 kolom), satu pernyataan per baris.
- Fungsi baru diberi docstring singkat dan type hint. Pakai `logging`, bukan `print`, kecuali pesan awal di `server.py`.
- Pesan kesalahan untuk pengguna: `Salah` di `layanan.py` dan `web/`, `ValueError` di `pembaca/`.
- Permintaan API selain GET wajib membawa header `X-Aplikasi: auto-cutting`.
- Di `app.js`, semua teks dari data harus lewat `esc()` sebelum masuk ke HTML.
