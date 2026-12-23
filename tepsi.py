#!/usr/bin/python3
# Lisans: GPL-3.0 (LICENSE dosyasına bak)
"""Tepsi (StatusNotifier): kapatınca arkada bekleyen programların simgelerini toplar.

zaman.py ayrı bir süreç olarak çalıştırır; satır satır JSON konuşurlar.
Çıktı: [{"id","ad","ipucu","ikon","yol","img","durum"}] listesi ya da {"no","c"} yanıtı.
Girdi: {"no": 1, "is": "ac" | "menu" | "sec", "id": "...", "oge": 5}
"""
import base64
import json
import os
import struct
import sys
import zlib

try:
    from gi.repository import Gio, GLib
except ImportError:
    print(json.dumps({"hata": "python3-gobject-base paketi kurulu değil."}), flush=True)
    sys.exit(3)

BEKCI = "org.kde.StatusNotifierWatcher"
OGE = "org.kde.StatusNotifierItem"
MENU = "com.canonical.dbusmenu"
XML = f"""<node><interface name="{BEKCI}">
<method name="RegisterStatusNotifierItem"><arg type="s" direction="in"/></method>
<method name="RegisterStatusNotifierHost"><arg type="s" direction="in"/></method>
<property name="RegisteredStatusNotifierItems" type="as" access="read"/>
<property name="IsStatusNotifierHostRegistered" type="b" access="read"/>
<property name="ProtocolVersion" type="i" access="read"/>
<signal name="StatusNotifierItemRegistered"><arg type="s"/></signal>
<signal name="StatusNotifierItemUnregistered"><arg type="s"/></signal>
<signal name="StatusNotifierHostRegistered"/>
</interface></node>"""


def yaz(o):
    print(json.dumps(o), flush=True)


def png(l):
    """IconPixmap (ARGB32, ağ sırası) içinden 48'e en yakınını PNG yapar."""
    l = [q for q in l if q[0] > 0 and q[1] > 0 and q[0] <= 512 and len(q[2]) == q[0] * q[1] * 4]
    if not l:
        return ""
    w, h, v = min(l, key=lambda q: (q[0] < 48, abs(q[0] - 48)))
    v = bytes(v)
    r = bytearray(len(v))
    r[0::4], r[1::4], r[2::4], r[3::4] = v[1::4], v[2::4], v[3::4], v[0::4]
    ham = b"".join(b"\0" + bytes(r[y * w * 4:(y + 1) * w * 4]) for y in range(h))

    def parca(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    return "data:image/png;base64," + base64.b64encode(
        b"\x89PNG\r\n\x1a\n" + parca(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
        + parca(b"IDAT", zlib.compress(ham)) + parca(b"IEND", b"")).decode()


class Tepsi:
    def __init__(self):
        self.oge, self.bekleyen = {}, 0
        self.dugum = Gio.DBusNodeInfo.new_for_xml(XML)
        self.dongu = GLib.MainLoop()
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        self.bus.register_object("/StatusNotifierWatcher", self.dugum.interfaces[0],
                                 self.cagri, self.ozellik, None)
        Gio.bus_own_name_on_connection(self.bus, BEKCI, Gio.BusNameOwnerFlags.NONE,
                                       self.basladi, self.olmadi)
        self.gelen = b""
        GLib.io_add_watch(GLib.IOChannel.unix_new(0), GLib.PRIORITY_DEFAULT,
                          GLib.IOCondition.IN | GLib.IOCondition.HUP, self.girdi)

    def basladi(self, *_):
        ad = f"org.kde.StatusNotifierHost-{os.getpid()}"
        Gio.bus_own_name_on_connection(self.bus, ad, Gio.BusNameOwnerFlags.NONE, None, None)
        self.sinyal("StatusNotifierHostRegistered", None)

    def olmadi(self, *_):
        yaz({"hata": "Tepsiyi başka bir program kullanıyor."})
        self.dongu.quit()

    def sinyal(self, ad, v):
        self.bus.emit_signal(None, "/StatusNotifierWatcher", BEKCI, ad, v)

    def ozellik(self, bus, kim, yol, ara, ad):
        if ad == "RegisteredStatusNotifierItems":
            return GLib.Variant("as", list(self.oge))
        return GLib.Variant("b", True) if ad == "IsStatusNotifierHostRegistered" \
            else GLib.Variant("i", 0)

    def cagri(self, bus, kim, yol, ara, metot, v, c):
        c.return_value(None)
        if metot != "RegisterStatusNotifierItem":
            return
        s = v.unpack()[0]
        ad, nesne = (kim, s) if s.startswith("/") else (s, "/StatusNotifierItem")
        no = ad + nesne
        if no in self.oge or len(self.oge) > 40:
            return
        q = self.oge[no] = {"ad": ad, "yol": nesne, "b": {}}
        q["izle"] = Gio.bus_watch_name_on_connection(
            self.bus, ad, Gio.BusNameWatcherFlags.NONE, None, lambda *_: self.gitti(no))
        q["sig"] = self.bus.signal_subscribe(ad, OGE, None, nesne, None,
                                             Gio.DBusSignalFlags.NONE, lambda *_: self.oku(no))
        self.sinyal("StatusNotifierItemRegistered", GLib.Variant("(s)", (no,)))
        self.oku(no)

    def gitti(self, no):
        q = self.oge.pop(no, None)
        if q:
            self.bus.signal_unsubscribe(q["sig"])
            Gio.bus_unwatch_name(q["izle"])
            self.sinyal("StatusNotifierItemUnregistered", GLib.Variant("(s)", (no,)))
            self.haber()

    def sor(self, ad, yol, ara, metot, v, sonra, tur=None, sure=4000):
        def bitti(b, r):
            try:
                c = b.call_finish(r)
                sonra(c.unpack() if c else (), None)
            except GLib.Error as h:
                sonra(None, h.message)
        self.bus.call(ad, yol, ara, metot, v, tur, Gio.DBusCallFlags.NONE, sure, None, bitti)

    def oku(self, no):
        q = self.oge.get(no)
        if not q:
            return

        def geldi(c, h):
            if c and no in self.oge:
                q["b"] = c[0]
                self.haber()
        self.sor(q["ad"], q["yol"], "org.freedesktop.DBus.Properties", "GetAll",
                 GLib.Variant("(s)", (OGE,)), geldi)

    def haber(self):
        if not self.bekleyen:
            self.bekleyen = GLib.timeout_add(80, self.yolla)

    def yolla(self):
        self.bekleyen, l = 0, []
        for no, q in self.oge.items():
            b = q["b"]
            if not b or b.get("Status") == "Passive":
                continue
            ip = b.get("ToolTip") or ("", [], "", "")
            dik = b.get("Status") == "NeedsAttention"
            ikon = (dik and b.get("AttentionIconName")) or b.get("IconName") or ""
            pix = (dik and b.get("AttentionIconPixmap")) or b.get("IconPixmap") or []
            l.append({"id": no, "kim": str(b.get("Id") or "")[:80],
                      "ad": str(b.get("Title") or b.get("Id") or "Program")[:60],
                      "ipucu": " ".join(str(x) for x in (ip[2], ip[3]) if x)[:200]
                      if len(ip) > 3 else "",
                      "ikon": ikon, "yol": str(b.get("IconThemePath") or ""),
                      "img": "" if ikon else png(pix), "pix": png(pix) if ikon else ""})
        yaz(sorted(l, key=lambda q: q["ad"].casefold()))
        return False

    # ---------------------------------------------------------- zaman.py'den gelen istekler
    def girdi(self, kanal, kosul):
        v = os.read(0, 65536)
        if not v:  # masaüstü kapandı
            self.dongu.quit()
            return False
        *satir, self.gelen = (self.gelen + v).split(b"\n")
        for s in satir:
            try:
                self.is_(json.loads(s))
            except (ValueError, KeyError, TypeError) as h:
                print("tepsi:", repr(h), file=sys.stderr)
        return True

    def is_(self, a):
        q, no = self.oge.get(a["id"]), a["no"]

        def don(c):
            yaz({"no": no, "c": c})
        if not q:
            return don("Program kapanmış.")
        menu = q["b"].get("Menu")
        if a["is"] == "ac":
            if q["b"].get("ItemIsMenu") and menu:
                return don("menu")
            self.sor(q["ad"], q["yol"], OGE, "Activate", GLib.Variant("(ii)", (0, 0)),
                     lambda c, h: don("" if not h else "menu" if menu else "Program yanıt vermedi."))
        elif not menu:
            don([] if a["is"] == "menu" else "Menüsü yok.")
        elif a["is"] == "menu":
            def agac(c, h):
                don(self.dal(c[1]) if c else [])

            def hazir(c, h):
                self.sor(q["ad"], menu, MENU, "GetLayout",
                         GLib.Variant("(iias)", (0, -1, [])), agac)
            self.sor(q["ad"], menu, MENU, "AboutToShow", GLib.Variant("(i)", (0,)), hazir, sure=800)
        elif a["is"] == "sec":
            self.sor(q["ad"], menu, MENU, "Event",
                     GLib.Variant("(isvu)", (int(a["oge"]), "clicked", GLib.Variant("i", 0),
                                             GLib.get_monotonic_time() // 1000 & 0xFFFFFFFF)),
                     lambda c, h: don("" if not h else "Program yanıt vermedi."))

    def dal(self, d, kat=0):
        l = []
        for no, b, alt in (d[2] if kat < 6 else []):
            if not b.get("visible", True):
                continue
            if b.get("type") == "separator":
                l.append({"ay": True})
                continue
            q = {"no": no, "t": str(b.get("label", "")).replace("__", "\1").replace("_", "")
                 .replace("\1", "_")[:120], "kap": not b.get("enabled", True)}
            if b.get("toggle-type"):
                q["is"] = b.get("toggle-state") == 1
            if alt or b.get("children-display") == "submenu":
                q["alt"] = self.dal((no, b, alt), kat + 1)
            l.append(q)
        while l and l[-1].get("ay"):
            l.pop()
        return l


if __name__ == "__main__":
    Tepsi().dongu.run()
