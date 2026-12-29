# Auto Cutting Ratio Recap

Aplikasi untuk mengisi report bulanan auto cutting dari LPD, PFC, dan daily Gedung A, C, D, E, H.
Berjalan di server sendiri. Setelah terpasang, tidak perlu internet dan tidak mengirim data ke luar.

## Kebutuhan server
- Windows atau Linux, 64-bit, dengan Python 3.10 ke atas (atau Docker)
- RAM kosong 2 GB (paling banyak terpakai saat membaca dan membuat report, sekitar 1,5 GB)
- Disk: sekitar 300 MB untuk daily asli (dihapus otomatis), ditambah 10 MB per bulan yang tetap disimpan
- Internet hanya saat pemasangan pertama

## Memasang

**Windows:** ekstrak folder ini, lalu klik dua kali `mulai-windows.bat`.

**Linux:** jalankan `./mulai-linux.sh`. Supaya menyala otomatis, sesuaikan `auto-cutting.service`, salin ke `/etc/systemd/system/`, lalu `sudo systemctl enable --now auto-cutting`.

**Docker:** jalankan `APP_PASSWORD=isi-password docker compose up -d --build`.

Buka `http://ALAMAT-SERVER:8080` dari komputer lain di jaringan. Kalau tidak bisa dibuka, minta IT membuka port 8080 di firewall server.

## Password
Isi `APP_PASSWORD` di `pengaturan.env`, lalu jalankan ulang aplikasi. Kalau dikosongkan, password acak dibuat dan tampil di jendela server. Satu password dipakai bersama oleh tim.

## Windows: menyala otomatis
Task Scheduler > Create Task > Trigger "At startup" > Action jalankan `mulai-windows.bat` > centang "Run whether user is logged on or not". Di tab Settings, matikan "Stop the task if it runs longer than".

## Pemakaian tiap bulan
1. Pilih bulan, unggah LPD dan daily. Daily boleh dicicil setiap hari.
2. Report acuan: bulan pertama harus diunggah. Setelah itu otomatis memakai hasil bulan sebelumnya di server. Kalau hasil itu Anda ubah lagi di Excel (misalnya mengisi IE), unggah versi yang sudah diubah.
3. Isi model baru dan nama yang belum dikenal, lalu buat report. Komponen model baru bisa diubah, ditambah, atau dihapus sebelum disimpan maupun sesudahnya lewat tombol Ubah komponen. Setelah itu buat ulang report-nya.

   Kalau daftar komponen model kurang lengkap, tekan Cek dari PFC di kartunya, lalu pilih PDF-nya. Komponen PFC yang belum ada ditampilkan beserta pcs dan Dev-nya, tinggal dicentang. Komponen yang sudah ada tidak diubah.

   Kalau di langkah Nama komponennya memang belum terdaftar di model, tekan Tambah komponen baru, lalu isi nama, pcs, dan Projection (Dev). Ini berlaku juga untuk model yang sudah ada di report. IE-nya kosong. Kalau salah, hapus di Kamus nama (model yang sudah ada di report) atau lewat Ubah komponen (model baru).

### Mengisi Projection (IE)
1. Buka Projection di kiri bawah, lalu unggah file IE satu model. Modelnya dipilih otomatis dari nama di file. Kalau tidak ketemu, pilih sendiri di daftar.
2. Kalau file punya beberapa bagian, misalnya reguler dan leather, pilih yang dipakai.
3. Periksa Perlu dicek: nama yang berbeda antara IE dan daftar komponen model. Centang kalau usulannya benar, atau pilih yang lain. Yang tidak dicentang tidak diubah.
4. Tekan Simpan, lalu buat ulang report-nya.

IE yang disimpan berlaku untuk semua bulan, dan nama yang sudah dijawab tidak ditanyakan lagi. Kalau salah, tekan Hapus IE dari file di model itu supaya kembali ke IE di report acuan.

### Mengisi Projection (Dev) yang kosong
Kalau ada model yang Dev-nya kosong di report acuan, buka Projection, pilih modelnya di Dev belum lengkap, lalu tekan Isi Dev dari PFC dan pilih PDF-nya. Cek namanya seperti pada IE, lalu simpan dan buat ulang report. Hanya Dev yang kosong yang diisi. Dev yang sudah ada tidak berubah, jadi kalau salah, ubah di Excel report acuan.

Kalau sudah punya `padanan_nama.xlsx` dari versi Colab, unggah sekali di langkah File. Isinya masuk ke kamus.

Server baru otomatis memakai kamus nama bawaan dari `app/kamus_awal.json`. Kamus yang sudah ada di server tidak pernah ditimpa.

## Cadangan dan keamanan
- Semua data ada di folder `data`. Cadangkan folder itu secara rutin.
- File yang diunggah ada di `data/bulan/<tahun-bulan>/file`, dengan nama aslinya: `LPD`, `Report acuan`, `Daily/Gedung A` sampai `H`, dan `Belum terbaca`. PFC ada di folder `pfc`. Boleh dibuka atau disalin, tetapi jangan diganti nama, dipindah, atau dihapus langsung dari folder. Hapus lewat aplikasi.
- PFC bersifat rahasia. Pakai aplikasi ini di jaringan internal saja, jangan dibuka ke internet tanpa HTTPS dan VPN.
- Jalankan hanya satu salinan aplikasi untuk satu folder `data`.

## Penghapusan daily otomatis
Excel daily asli dihapus 30 hari setelah bulan berakhir. Jumlah harinya diatur lewat `HAPUS_DAILY_HARI` di `pengaturan.env` (0 = tidak pernah).
- Hanya terhapus kalau report bulan itu sudah dibuat, file sudah tersimpan minimal selama jumlah hari itu, dan datanya sudah terbaca.
- Yang tetap disimpan: hasil baca daily, LPD, report acuan, report hasil, PFC, dan kamus. Report tetap bisa dibuat ulang.
- Aplikasi memeriksa saat dinyalakan dan setiap 12 jam.

## Memperbarui
Ganti folder `app` dengan yang baru dan jalankan ulang. Jangan hapus folder `data`.
Kode ada di `app/auto_cutting` (pembaca file, report, proses, dan API), tampilan di `app/static`, dan titik masuknya `app/server.py`.

## Untuk pengembang
Pasang alatnya sekali dengan `python -m pip install -r requirements-dev.txt`, lalu jalankan dari folder ini:
- `python -m pytest` untuk tes. Tes memakai file tiruan dan folder sementara, tidak menyentuh folder `data`.
- `python -m black app tests` dan `python -m ruff check app tests` untuk merapikan dan memeriksa kode.
