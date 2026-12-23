#!/usr/bin/env python3
"""Gece ışığı: bütün ekranların rengini ısıtır (wlr-gamma-control). Ek paket gerekmez.

Girdiden satır satır "yeşil mavi" oranları okur (örnek: 0.80 0.57). Girdi kapanınca
program biter, renkler kendiliğinden eski hâline döner.
"""
import array
import os
import select
import socket
import struct
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pencereler import Baglanti  # noqa: E402


class Gece(Baglanti):
    YON = "zwlr_gamma_control_manager_v1"

    def __init__(self):
        super().__init__()
        self.yon, self.cikis, self.kol, self.oran = None, [], {}, (1.0, 1.0)

    def kayitli(self, ad, arayuz, surum):
        if arayuz == self.YON:
            self.yon = self.bagla(ad, arayuz, 1)
        elif arayuz == "wl_output":
            c = self.bagla(ad, arayuz, 1)
            self.cikis.append(c)
            if self.kol or self.yon and getattr(self, "hazir", False):
                self.tut(c)  # sonradan takılan ekran

    def tut(self, c):
        n = self.yeni()
        self.kol[n] = 0
        self.yaz(self.yon, 0, struct.pack("<II", n, c))

    def olay(self, nesne, i, v):
        super().olay(nesne, i, v)
        if nesne in self.kol:
            if i == 0:
                self.kol[nesne] = struct.unpack("<I", v)[0]
                self.boya(nesne)
            elif i == 1:  # ekran desteklemiyor ya da çıkarıldı
                del self.kol[nesne]

    def boya(self, n):
        b = self.kol.get(n)
        if not b:
            return
        r = array.array("H")
        for k in (1.0, *self.oran):
            r.extend(round(65535 * k * i / max(1, b - 1)) for i in range(b))
        with tempfile.TemporaryFile() as f:
            f.write(r.tobytes())
            f.flush()
            f.seek(0)
            self.s.sendmsg([struct.pack("<II", n, 8 << 16)],
                           [(socket.SOL_SOCKET, socket.SCM_RIGHTS, struct.pack("i", f.fileno()))])

    def calis(self):
        if not self.baglan() or not self.yon:
            print("yok", flush=True)
            return 1
        for c in self.cikis:
            self.tut(c)
        self.bekle()
        self.hazir = True
        print("tamam" if self.kol else "yok", flush=True)
        if not self.kol:
            return 1
        kalan = b""
        while True:
            h, _, _ = select.select([self.s, 0], [], [])
            if self.s in h:
                self.al()
            if 0 in h:
                v = os.read(0, 4096)
                if not v:
                    return 0
                *l, kalan = (kalan + v).split(b"\n")
                if l:
                    try:
                        g, m = (max(.2, min(1.0, float(x))) for x in l[-1].split())
                    except ValueError:
                        continue
                    self.oran = (g, m)
                    for n in list(self.kol):
                        self.boya(n)


if __name__ == "__main__":
    try:
        sys.exit(Gece().calis())
    except (OSError, KeyboardInterrupt):
        sys.exit(1)
