# Lisans: GPL-3.0 (LICENSE dosyasına bak)
"""Ekranın en üst katmanına küçük bir resim koyar (wlr-layer-shell).

Hiçbir pencereye bağlı değildir: tam ekran uygulamaların da üstünde durur, klavyeyi ve tıklamayı almaz.
Ek paket gerekmesin diye Wayland'la doğrudan konuşur. Kapatınca bağlantı biter, resim ekrandan kalkar.
"""
import os
import select
import socket
import struct
import time


class Katman:
    def __init__(self, en, boy, alt, olcek=1, sure=0.6):
        """en, boy: resmin boyu; alt: ekranın altından uzaklık. Olmazsa OSError verir."""
        self.en, self.boy, self.olcek = en, boy, olcek
        self.son, self.tampon, self.kalan, self.var = 1, b"", [], {}
        self.hazir = self.kapandi = False
        yol = os.environ.get("WAYLAND_DISPLAY") or "wayland-0"
        if not yol.startswith("/"):
            yol = os.path.join(os.environ.get("XDG_RUNTIME_DIR", ""), yol)
        self.s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM | socket.SOCK_CLOEXEC)
        try:
            self.s.settimeout(sure)
            self.s.connect(yol)
            self.kayit = self.yeni()
            self.yolla(1, 1, "I", self.kayit)
            self.tamam = self.yeni()
            self.bitti = False
            self.yolla(1, 0, "I", self.tamam)
            self.bekle(lambda: self.bitti, sure)
            self.yuzeyler = self.bagla("wl_compositor", 3)
            self.shm = self.bagla("wl_shm", 1)
            kat = self.bagla("zwlr_layer_shell_v1", 1)
            self.yuzey = self.yeni()
            self.yolla(self.yuzeyler, 0, "I", self.yuzey)
            self.kat = self.yeni()
            self.yolla(kat, 0, "IIIIs", self.kat, self.yuzey, 0, 3, "zaman-gosterge")
            self.yolla(self.kat, 0, "II", en, boy)
            self.yolla(self.kat, 1, "I", 2)  # alt kenara, ortalı
            self.yolla(self.kat, 2, "i", -1)
            self.yolla(self.kat, 3, "iiii", 0, 0, alt, 0)
            self.yolla(self.kat, 4, "I", 0)
            bos = self.yeni()  # boş bölge: tıklama arkadakine geçer
            self.yolla(self.yuzeyler, 1, "I", bos)
            self.yolla(self.yuzey, 5, "I", bos)
            self.yolla(self.yuzey, 8, "i", olcek)
            self.yolla(self.yuzey, 6, "")
            self.bekle(lambda: self.hazir, sure)
        except BaseException:
            self.kapat()
            raise

    def yeni(self):
        self.son += 1
        return self.son

    def yolla(self, nesne, islem, bicim, *a, fd=None):
        g = b""
        for b, v in zip(bicim, a):
            if b == "s":
                v = v.encode() + b"\0"
                g += struct.pack("=I", len(v)) + v + b"\0" * (-len(v) % 4)
            else:
                g += struct.pack("=" + b, v)
        g = struct.pack("=II", nesne, (len(g) + 8) << 16 | islem) + g
        if fd is None:
            self.s.sendall(g)
        else:
            socket.send_fds(self.s, [g], [fd])

    def bagla(self, ad, surum):
        if ad not in self.var or self.var[ad][1] < surum:
            raise OSError(f"{ad} yok")
        n = self.yeni()
        self.yolla(self.kayit, 0, "IsII", self.var[ad][0], ad, surum, n)
        return n

    def oku(self):
        g = self.s.recv(65536)
        if not g:
            raise OSError("Wayland bağlantısı kapandı")
        self.tampon += g
        while len(self.tampon) >= 8:
            nesne, b = struct.unpack_from("=II", self.tampon)
            boy, olay = b >> 16, b & 0xffff
            if boy < 8 or len(self.tampon) < boy:
                break
            v, self.tampon = self.tampon[8:boy], self.tampon[boy:]
            if nesne == 1 and olay == 0:
                raise OSError("Wayland: " + v[12:].split(b"\0")[0].decode(errors="replace"))
            if nesne == self.kayit and olay == 0:
                no, uz = struct.unpack_from("=II", v)
                surum = struct.unpack_from("=I", v, 8 + uz + (-uz % 4))[0]
                self.var[v[8:8 + uz - 1].decode()] = (no, surum)
            elif nesne == self.tamam:
                self.bitti = True
            elif nesne == getattr(self, "kare", 0):
                self.cizildi = True
            elif nesne == getattr(self, "kat", 0):
                if olay == 0:
                    self.yolla(self.kat, 6, "I", struct.unpack_from("=I", v)[0])
                    self.hazir = True
                else:
                    self.kapandi = True

    def bekle(self, oldu, sure):
        son = time.monotonic() + sure
        while not oldu():
            kalan = son - time.monotonic()
            if kalan <= 0 or not select.select([self.s], [], [], kalan)[0]:
                raise TimeoutError("Wayland yanıt vermedi")
            self.oku()

    def ciz(self, veri):
        """veri: en*olcek x boy*olcek, satırları bitişik 32 bitlik (BGRX) resim."""
        while select.select([self.s], [], [], 0)[0]:
            self.oku()
        if self.kapandi:
            raise OSError("Katman kapandı")
        w, h = self.en * self.olcek, self.boy * self.olcek
        if len(veri) != w * h * 4:
            raise OSError("Resmin boyu yanlış")
        fd = os.memfd_create("zaman-gosterge", os.MFD_CLOEXEC)
        try:
            with open(fd, "wb", closefd=False) as d:
                d.write(veri)
            havuz, resim = self.yeni(), self.yeni()
            self.yolla(self.shm, 0, "Ii", havuz, len(veri), fd=fd)
        finally:
            os.close(fd)
        self.yolla(havuz, 0, "IiiiiI", resim, 0, w, h, w * 4, 1)
        self.yolla(havuz, 1, "")
        self.yolla(self.yuzey, 1, "Iii", resim, 0, 0)
        self.yolla(self.yuzey, 2, "iiii", 0, 0, self.en, self.boy)
        self.kare, self.cizildi = self.yeni(), False
        self.yolla(self.yuzey, 3, "I", self.kare)
        self.yolla(self.yuzey, 6, "")
        try:
            self.bekle(lambda: self.cizildi or self.kapandi, 0.3)
        except TimeoutError:  # ekran o an yenilenmiyor; resim yine de yollandı
            pass
        return self.cizildi

    def kapat(self):
        self.s.close()
