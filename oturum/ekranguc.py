#!/usr/bin/env python3
"""Ekranları kapatır ya da açar (wlr-output-power-management). Kullanım: ekranguc.py ac|kapat

Ek paket gerekmez, Wayland'la doğrudan konuşur. Pencerelerin yeri bozulmaz.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pencereler import Baglanti  # noqa: E402


class Guc(Baglanti):
    YON = "zwlr_output_power_manager_v1"

    def __init__(self):
        super().__init__()
        self.cikis, self.yon = [], None

    def kayitli(self, ad, arayuz, surum):
        if arayuz == self.YON:
            self.yon = self.bagla(ad, arayuz, 1)
        elif arayuz == "wl_output":
            self.cikis.append(self.bagla(ad, arayuz, 1))

    def yap(self, ac):
        if not self.baglan() or not self.yon:
            return False
        for c in self.cikis:
            n = self.yeni()
            self.yaz(self.yon, 0, struct.pack("<II", n, c))
            self.yaz(n, 0, struct.pack("<I", int(ac)))
        self.bekle()
        self.s.close()
        return True


if __name__ == "__main__":
    sys.exit(0 if Guc().yap(sys.argv[1:] == ["ac"]) else 1)
