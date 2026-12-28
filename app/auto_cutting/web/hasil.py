"""Langkah Report: buat dan unduh hasil."""

from flask import Blueprint, abort, send_file

from ..layanan import buat_report
from .konteks import simpanan, tampil

rute = Blueprint("hasil", __name__, url_prefix="/api/bulan")


@rute.post("/<b>/proses")
def proses(b):
    with simpanan().kunci:
        B = simpanan().bulan(b)
        buat_report(simpanan(), B)
        return tampil(B)


@rute.get("/<b>/unduh/<j>")
def unduh(b, j):
    B = simpanan().bulan(b)
    h = B.s.get("hasil")
    if not h or j not in ("report", "cek"):
        abort(404)
    return send_file(B.p("hasil", h[j]), as_attachment=True, download_name=h[j])
