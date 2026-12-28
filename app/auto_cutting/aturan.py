"""Aturan bisnis yang tetap: gedung, mesin OKC, dan padanan nama bawaan."""

GEDUNG = ["A", "C", "D", "E", "H"]

MESIN_OKC = {"COMELZ", "EMMA", "GBOS", "WINWINGS"}  # selain ini: LASER, sisanya Manual

# Padanan yang sudah dikonfirmasi: (jenis, model, nama di file, padanan)
PADANAN_BAWAAN = [
    ("MODEL DAILY", "", "ADIZERO DROPSET PRO", "ADIZERO DROPSET PRO TRAINER W"),
    # hanya beda penulisan antara LPD dan report (qty di Data Cutting Oktober sama persis)
    ("MODEL LPD", "", "RUNFALCON 6 ATR WR M", "RUNFALCON 6 ATR M"),
    ("MODEL LPD", "", "RUNFALCON 6 ATR WR W", "RUNFALCON 6 ATR W"),
    (
        "KOMPONEN",
        "ADISTAR CONTROL 2 U",
        "RAM (Toecap & Collar Olay)",
        "Toe Cap (First Cut); Toe Cap (Re Cut); Collar Olay Lat/Med (First Cut); Collar Olay Lat/Med (Re Cut)",
    ),
]
