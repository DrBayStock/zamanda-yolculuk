# Lisans: GPL-3.0 (LICENSE dosyasına bak)
"""Açık pencereleri izler ve yönetir (wlr-foreign-toplevel-management).

labwc gibi pencere yöneticilerinde çalışır; KDE ve GNOME bu dili konuşmaz, orada
başlat() False döndürür. Ek paket gerekmez, Wayland'la doğrudan konuşur.
"""
import os
import socket
import struct
import threading

YONETICI = "zwlr_foreign_toplevel_manager_v1"


class Baglanti:
    """Wayland'la en yalın konuşma: kayıt defteri, bağlama, mesaj okuma."""

    def __init__(self):
        self.sira = 1

    # --- mesaj yazma
    def yaz(self, nesne, islem, veri=b""):
        self.s.sendall(struct.pack("<II", nesne, (8 + len(veri)) << 16 | islem) + veri)

    def yeni(self):
        self.sira += 1
        return self.sira

    @staticmethod
    def metin(s):
        b = s.encode() + b"\0"
        return struct.pack("<I", len(b)) + b + b"\0" * (-len(b) % 4)

    @staticmethod
    def oku_metin(v):
        n = struct.unpack_from("<I", v)[0]
        return v[4:4 + max(0, n - 1)].decode(errors="replace")

    def baglan(self):
        ad = os.environ.get("WAYLAND_DISPLAY")
        if not ad:
            return False
        yol = ad if ad.startswith("/") else os.path.join(os.environ.get("XDG_RUNTIME_DIR", ""), ad)
        try:
            self.s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            self.s.settimeout(3)
            self.s.connect(yol)
            self.kayit = self.yeni()
            self.yaz(1, 1, struct.pack("<I", self.kayit))
            self.tampon = b""
            self.bekle()
        except OSError:
            return False
        return True

    def bekle(self):
        """Gönderdiklerimiz işlenene kadar okur."""
        self.es = self.yeni()
        self.yaz(1, 0, struct.pack("<I", self.es))
        self.bitti = False
        while not self.bitti:
            self.al()

    def al(self):
        v = self.s.recv(65536)
        if not v:
            raise OSError("bağlantı kapandı")
        self.tampon += v
        while len(self.tampon) >= 8:
            nesne, b = struct.unpack_from("<II", self.tampon)
            boy = b >> 16
            if boy < 8:
                raise OSError("bozuk mesaj")
            if len(self.tampon) < boy:
                break
            veri, self.tampon = self.tampon[8:boy], self.tampon[boy:]
            self.olay(nesne, b & 0xFFFF, veri)

    def olay(self, nesne, i, v):
        if nesne == 1 and i == 0:
            raise OSError("wayland hatası")
        if nesne == self.kayit and i == 0:
            self.kayitli(struct.unpack_from("<I", v)[0], self.oku_metin(v[4:]),
                         struct.unpack_from("<I", v, len(v) - 4)[0])
        elif nesne == self.es:
            self.bitti = True

    def kayitli(self, ad, arayuz, surum):
        pass

    def bagla(self, ad, arayuz, surum):
        n = self.yeni()
        self.yaz(self.kayit, 0, struct.pack("<I", ad) + self.metin(arayuz)
                 + struct.pack("<II", surum, n))
        return n


class Pencereler(Baglanti):
    def __init__(self, degisti):
        super().__init__()
        self.degisti = degisti          # degisti([...]) başka iş parçacığından çağrılır
        self.kilit = threading.Lock()
        self.p = {}
        self.yon = self.seat = None

    def basla(self):
        if not self.baglan():
            return False
        if not self.yon:
            self.s.close()
            return False
        self.s.settimeout(None)
        threading.Thread(target=self.dongu, daemon=True).start()
        return True

    def dongu(self):
        try:
            while True:
                self.al()
        except OSError:
            self.p = {}

    def kayitli(self, ad, arayuz, surum):
        if arayuz == YONETICI and not self.yon:
            self.yon = self.bagla(ad, arayuz, min(surum, 3))
        elif arayuz == "wl_seat" and not self.seat:
            self.seat = self.bagla(ad, arayuz, 1)

    def olay(self, nesne, i, v):
        super().olay(nesne, i, v)
        if nesne == self.yon and i == 0:
            with self.kilit:
                self.p[struct.unpack("<I", v)[0]] = {"ad": "", "app": "", "durum": set()}
        elif nesne in self.p:
            q = self.p[nesne]
            if i == 0:
                q["ad"] = self.oku_metin(v)
            elif i == 1:
                q["app"] = self.oku_metin(v)
            elif i == 4:
                n = struct.unpack_from("<I", v)[0] // 4
                q["durum"] = set(struct.unpack_from(f"<{n}I", v, 4))
            elif i == 5:
                self.degisti(self.liste())
            elif i == 6:
                with self.kilit:
                    del self.p[nesne]
                self.yaz(nesne, 7)
                self.degisti(self.liste())

    # --- dışarıya
    def liste(self):
        with self.kilit:
            return [{"no": n, "ad": q["ad"], "app": q["app"], "kucuk": 1 in q["durum"],
                     "onde": 2 in q["durum"]} for n, q in self.p.items()]

    def yap(self, no, is_):
        with self.kilit:
            if no not in self.p:
                return
            if is_ == "ac":
                self.yaz(no, 3)
                if self.seat:
                    self.yaz(no, 4, struct.pack("<I", self.seat))
            elif is_ == "kucult":
                self.yaz(no, 2)
            elif is_ == "kapat":
                self.yaz(no, 5)
