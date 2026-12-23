#!/usr/bin/env python3
"""Sistem hizmetine (AccountsService) tek bir çağrı. İstek girişten JSON olarak gelir; böylece
şifre özeti komut satırında görünmez. Gerekirse sistem kendi parola penceresini açar."""
import json
import sys

from gi.repository import Gio, GLib

q = json.load(sys.stdin)
try:
    r = Gio.bus_get_sync(Gio.BusType.SYSTEM).call_sync(
        "org.freedesktop.Accounts", q["yol"], q["arayuz"], q["is"],
        GLib.Variant(q["imza"], tuple(q["v"])) if q["imza"] else None, None,
        Gio.DBusCallFlags.ALLOW_INTERACTIVE_AUTHORIZATION, q["sure"] * 1000)
    print(json.dumps({"v": r.unpack() if r else []}, default=str))
except GLib.Error as h:
    print(json.dumps({"hata": h.message}))
