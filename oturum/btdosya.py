#!/usr/bin/env python3
"""Bluetooth ile dosya gönderir ve alır (BlueZ'in obexd hizmeti).
  btdosya.py gonder MAC dosya...     btdosya.py al KLASOR
Olanları satır satır JSON olarak yazar. Gelen her dosya için "sor" der, girişten "evet" bekler."""
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

from gi.repository import Gio, GLib

OB = "org.bluez.obex"
d = Gio.bus_get_sync(Gio.BusType.SESSION)
dongu = GLib.MainLoop()


def yaz(**k):
    print(json.dumps(k, ensure_ascii=False), flush=True)


def cagir(yol, ar, is_, v=None, sure=40):
    r = d.call_sync(OB, yol, ar, is_, v, None, 0, sure * 1000)
    return r.unpack() if r else ()


def hata(h):
    t = h.message
    if "ServiceUnknown" in t or "not provided" in t:
        return "paket"
    if "UnknownObject" in t or "UnknownMethod" in t:
        return "Bluetooth dosya hizmeti yanıt vermiyor."
    return "Bağlanılamadı. Cihaz açık, yakında ve dosya almaya hazır mı?"


def oku(yol, ad):
    try:
        return cagir(yol, "org.freedesktop.DBus.Properties", "Get", GLib.Variant("(ss)", (OB + ".Transfer1", ad)), 5)[0]
    except GLib.Error:
        return None


def izle(bitti):
    """Aktarımların ilerlemesi ve sonucu."""
    def gel(_b, _k, yol, _a, _s, v):
        ar, o, _ = v.unpack()
        if ar == OB + ".Transfer1" and ("Transferred" in o or "Status" in o):
            bitti(yol, o.get("Status"), o.get("Transferred"))
    d.signal_subscribe(OB, "org.freedesktop.DBus.Properties", "PropertiesChanged", None, None, 0, gel)


def aygit(mac, is_, *v, sure=30):
    """Cihazın kendisine (BlueZ) çağrı; cihaz hiç duymuyorsa hatası page-timeout olur."""
    b = Gio.bus_get_sync(Gio.BusType.SYSTEM)
    for k in range(4):
        try:
            r = b.call_sync("org.bluez", f"/org/bluez/hci{k}/dev_" + mac.replace(":", "_"), *is_, *v, None, 0, sure * 1000)
            return r.unpack() if r else ()
        except GLib.Error as h:
            if "UnknownObject" not in h.message and "doesn't exist" not in h.message:
                raise
    raise GLib.Error("cihaz yok")


def ikizi(mac, ad):
    """Aynı adda, eşleşmemiş başka bir cihaz görünüyor mu? (Telefon değişince ya da sıfırlanınca adresi değişir.)"""
    try:
        r = Gio.bus_get_sync(Gio.BusType.SYSTEM).call_sync(
            "org.bluez", "/", "org.freedesktop.DBus.ObjectManager", "GetManagedObjects", None, None, 0, 5000).unpack()[0]
    except GLib.Error:
        return False
    l = [o["org.bluez.Device1"] for o in r.values() if "org.bluez.Device1" in o]
    return any(q.get("Alias") == ad and q.get("Address") != mac and not q.get("Paired") for q in l)


def baglan(mac):
    """(oturum, bağlantıyı biz mi kurduk). Telefonun Bluetooth'u kapalıysa iki dakika açılmasını bekler."""
    ad, once, bitis, biz = mac, False, time.monotonic() + 120, False
    P = ("org.freedesktop.DBus.Properties", "Get")
    try:
        ad = aygit(mac, P, GLib.Variant("(ss)", ("org.bluez.Device1", "Alias")))[0]
        once = aygit(mac, P, GLib.Variant("(ss)", ("org.bluez.Device1", "Connected")))[0]
    except GLib.Error:
        pass
    yaz(is_="durum", yazi="Bağlanıyor…")
    deneme = 0
    while True:
        try:
            return cagir("/org/bluez/obex", OB + ".Client1", "CreateSession",
                         GLib.Variant("(sa{sv})", (mac, {"Target": GLib.Variant("s", "opp")})))[0], biz
        except GLib.Error as h:
            if hata(h) == "paket":
                yaz(is_="hata", yazi="paket")
                return None, biz
        try:  # neden olmadı: cihaz duymuyor mu, yoksa duyup istemiyor mu
            aygit(mac, ("org.bluez.Device1", "Connect"), None)
            biz, duydu = not once, True
        except GLib.Error as h:
            duydu = not re.search(r"page-timeout|Host is down|unknown|abort|InProgress|in progress|Timeout", h.message, re.I)
        if duydu:
            deneme += 1
            if deneme > 2:
                yaz(is_="hata", yazi=f"{ad} bulundu ama dosyayı kabul etmedi. Telefonda gelen isteği onayla; "
                                     "olmazsa cihazı unutup yeniden eşleştir.")
                birak(mac, biz)
                return None, biz
        elif ikizi(mac, ad):
            yaz(is_="hata", yazi=f"Eşleşmiş {ad} yanıt vermiyor ama yakında aynı adda, eşleşmemiş bir cihaz var. Telefonun "
                                 "sıfırlandıysa ya da değiştiyse eskisini unut, yenisini eşleştir.")
            return None, biz
        elif time.monotonic() > bitis:
            yaz(is_="hata", yazi=f"{ad} yanıt vermiyor. Bluetooth’u açık ve yakında olduğundan emin olup yeniden dene.")
            return None, biz
        else:
            yaz(is_="durum", yazi=f"{ad} yanıt vermiyor. Bluetooth’unu aç ve yaklaştır, açılınca kendiliğinden gönderilecek.")
        time.sleep(1)


def birak(mac, biz):
    """Bağlantıyı biz kurduysak bırak; telefonun sesi bilgisayara geçmiş kalmasın."""
    if biz:
        try:
            aygit(mac, ("org.bluez.Device1", "Disconnect"), None, sure=10)
        except GLib.Error:
            pass


def gonder(mac, l):
    boy = [max(1, os.path.getsize(y)) for y in l]
    otur, bagladik = baglan(mac)
    if not otur:
        return
    s = {"i": 0, "yol": None}

    def sira():
        if s["i"] >= len(l):
            yaz(is_="bitti")
            return dongu.quit()
        yaz(is_="ilerleme", ad=Path(l[s["i"]]).name, no=s["i"] + 1, top=len(l), yuzde=0)
        try:
            s["yol"] = cagir(otur, OB + ".ObjectPush1", "SendFile", GLib.Variant("(s)", (l[s["i"]],)))[0]
            st = oku(s["yol"], "Status")
            if st in ("complete", "error"):
                gel(s["yol"], st, None)
        except GLib.Error as h:
            yaz(is_="hata", yazi=hata(h))
            dongu.quit()

    def gel(yol, durum, gecen):
        if yol != s["yol"]:
            return
        if durum == "error":
            yaz(is_="hata", yazi="Aktarım tamamlanamadı. Karşı taraf reddetmiş olabilir.")
            return dongu.quit()
        if durum == "complete":
            s["yol"] = None
            s["i"] += 1
            return sira()
        if gecen is not None:
            yaz(is_="ilerleme", ad=Path(l[s["i"]]).name, no=s["i"] + 1, top=len(l),
                yuzde=min(99, round(gecen / boy[s["i"]] * 100)))
    izle(gel)
    sira()
    dongu.run()
    birak(mac, bagladik)


AJAN = f"""<node><interface name="{OB}.Agent1"><method name="Release"/><method name="Cancel"/>
<method name="AuthorizePush"><arg type="o" direction="in"/><arg type="s" direction="out"/></method></interface></node>"""


def al(klasor):
    klasor = Path(klasor)
    bek, izin = {}, {}

    def is_geldi(_c, _g, _y, _a, ad, v, cevap):
        if ad != "AuthorizePush":
            cevap.return_value(None)
            return
        y = v.unpack()[0]
        n = os.path.basename(str(oku(y, "Name") or "dosya")).lstrip(".") or "dosya"
        bek[y] = (cevap, n)
        yaz(is_="sor", no=y, ad=n, boy=oku(y, "Size") or 0)

    d.register_object("/zamanda/ajan", Gio.DBusNodeInfo.new_for_xml(AJAN).interfaces[0], is_geldi, None, None)
    try:
        cagir("/org/bluez/obex", OB + ".AgentManager1", "RegisterAgent", GLib.Variant("(o)", ("/zamanda/ajan",)))
    except GLib.Error as h:
        return yaz(is_="hata", yazi=hata(h))

    def satir(k, _):
        s = sys.stdin.readline()
        if not s:
            dongu.quit()
            return False
        try:
            q = json.loads(s)
        except ValueError:
            return True
        c, n = bek.pop(q.get("no"), (None, ""))
        if c and q.get("evet"):
            izin[q["no"]] = (n, oku(q["no"], "Size") or 1)
            c.return_value(GLib.Variant("(s)", (n,)))
        elif c:
            c.return_dbus_error(OB + ".Error.Rejected", "istenmedi")
        return True

    def gel(yol, durum, gecen):
        if yol not in izin:
            return
        n, boy = izin[yol]
        if durum == "complete":
            kay = oku(yol, "Filename") or str(Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache", "obexd", n))
            del izin[yol]
            try:
                klasor.mkdir(parents=True, exist_ok=True)
                h, i = klasor / n, 1
                while h.exists():
                    h = klasor / f"{Path(n).stem} ({i}){Path(n).suffix}"
                    i += 1
                shutil.move(kay, h)
                yaz(is_="geldi", ad=h.name, yol=str(h))
            except OSError:
                yaz(is_="hata", yazi=f"“{n}” alındı ama klasöre konamadı.")
        elif durum == "error":
            del izin[yol]
            yaz(is_="hata", yazi=f"“{n}” tamamlanamadı.")
        elif gecen is not None:
            yaz(is_="ilerleme", ad=n, no=1, top=1, yuzde=min(99, round(gecen / boy * 100)))
    izle(gel)
    GLib.io_add_watch(GLib.IOChannel.unix_new(0), GLib.IO_IN | GLib.IO_HUP, satir)
    yaz(is_="hazir")
    dongu.run()


try:
    gonder(sys.argv[2], sys.argv[3:]) if sys.argv[1] == "gonder" else al(sys.argv[2])
except KeyboardInterrupt:
    pass
