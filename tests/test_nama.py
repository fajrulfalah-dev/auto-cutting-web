"""Aturan pencocokan nama model dan komponen."""

import pytest

from auto_cutting.nama import cocok_komp, cocok_model, kunci, sama_model

MODEL = ["RUNFALCON 6 M", "RUNFALCON 6 W", "RUNFALCON 6 M WIDE", "RUNFALCON 6 M EXTRA WIDE"]


@pytest.mark.parametrize(
    "nama, hasil",
    [
        ("RUNFALCON 6 M", ["RUNFALCON 6 M"]),
        ("RUNFALCON 6.0 M/W", ["RUNFALCON 6 M", "RUNFALCON 6 W"]),
        ("RUNFALCON 6 M WIDE", ["RUNFALCON 6 M WIDE"]),
        ("RUNFALCON 6 M EXTRA WIDE", ["RUNFALCON 6 M EXTRA WIDE"]),
        ("RUNFALCON 6 M/W/WIDE", MODEL),
        ("RUNFALCON 7 M", []),
    ],
)
def test_wide_dan_extra_wide_terpisah(nama, hasil):
    assert cocok_model(nama, MODEL) == hasil


def test_sama_model_tidak_menyamakan_wide():
    assert sama_model("RUNFALCON 6 M WIDE", ["RUNFALCON 6 M"]) is None
    assert sama_model("GAZELLE UNISEX", ["GAZELLE U"]) == "GAZELLE U"


@pytest.mark.parametrize(
    "nama, daftar, hasil",
    [
        ("Heel L/M", ["Heel Lat", "Heel Med", "Vamp"], [0, 1]),
        ("Heel Lateral", ["Heel Lat", "Heel Med"], [0]),
        ("Toe Cap", ["Toe Cap", "Toe Cap Recut"], [0]),
        ("Toe Cap", ["Toe Cap (First Cut)", "Toe Cap (Re Cut)"], [0, 1]),
        ("Toe Cap", ["Toe Cap (Re Cut)"], []),
        ("Collar Olay", ["Collar Overlay"], [0]),
    ],
)
def test_cocok_komponen(nama, daftar, hasil):
    assert cocok_komp(nama, daftar) == hasil


def test_kunci_kamus_mengabaikan_beda_penulisan():
    assert kunci("MODEL DAILY", "", "Samba 2.0 m") == kunci("MODEL DAILY", "", "SAMBA 2 M")
