import pytest

import contoh
from auto_cutting.konfigurasi import Konfigurasi
from auto_cutting.web import buat_aplikasi


@pytest.fixture(scope="session")
def berkas(tmp_path_factory):
    """Path semua file tiruan."""
    return contoh.buat_semua(tmp_path_factory.mktemp("contoh"))


@pytest.fixture
def app(tmp_path):
    """Aplikasi dengan folder data sementara; tidak membaca pengaturan.env."""
    return buat_aplikasi(Konfigurasi(data_dir=str(tmp_path / "data"), password="uji"))
