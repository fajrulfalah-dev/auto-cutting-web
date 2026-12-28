"""Halaman depan, file statis, dan pemeriksaan kesehatan server."""

import os

from flask import Blueprint, send_from_directory

rute = Blueprint("halaman", __name__)
STATIC = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "static"
)  # app/static


@rute.get("/")
def depan():
    return send_from_directory(STATIC, "index.html", max_age=0)


@rute.get("/static/<path:f>")
def statis(f):
    return send_from_directory(STATIC, f, max_age=0)


@rute.get("/sehat")
def sehat():
    return "ok"
