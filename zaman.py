#!/usr/bin/env python3
# Lisans: GPL-3.0 (LICENSE dosyasına bak)
"""Zamanda Yolculuk (Time Travel): Windows 3.1 havasında masaüstü.

Olduğu gibi çalıştırılırsa şimdiki masaüstünde normal bir pencere olur. --oturum ile
(oturum/baslat.sh çağırır) kendi Wayland oturumunun masaüstüdür. KDE ya da GNOME
ayarlarına dokunmaz.
Kendi kayıtları: ~/.local/share/zamanda-yolculuk
"""
import base64
import json
import os
import platform
import re
import secrets
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ILK_ORTAM = dict(os.environ)  # açılan programlara bizim ayarlarımız geçmesin

try:
    from PyQt6.QtCore import (QBuffer, QByteArray, QEvent, QFile, QFileSystemWatcher, QIODevice, QLockFile, QMimeDatabase, QObject,
    QPoint, QProcess, QRunnable, QStandardPaths, QThreadPool, QTimer, QUrl, QUrlQuery, Qt,
    pyqtClassInfo, pyqtSignal, pyqtSlot)
    from PyQt6.QtDBus import QDBusConnection, QDBusMessage
    from PyQt6.QtGui import QColor, QIcon, QImage, QImageReader, QKeySequence, QShortcut
    from PyQt6.QtWebChannel import QWebChannel
    from PyQt6.QtWebEngineCore import (QWebEnginePage, QWebEngineProfile, QWebEngineScript,
                                       QWebEngineSettings)
    from PyQt6.QtWebEngineWidgets import QWebEngineView
    from PyQt6.QtWidgets import (QApplication, QFileDialog, QMainWindow, QMenu, QMessageBox, QStyleFactory)
except ImportError as h:
    print("Eksik paket var:", h)
    import paket
    print("Kurmak için: ", paket.kur_yaz("python3-pyqt6-webengine") or "PyQt6 ve PyQt6-WebEngine paketleri")
    sys.exit(1)

import bicim
import dil
import dosyalar
import ekler
import genel
import guncelle
import gunluk
import masaustu
import pencereler
import programlar
import sistem
import ucbirim
import yeni

SURUM = "1.10.0"
ACILIS = secrets.token_hex(8)  # her açılışta değişir: "Seçimimi hatırla" kapatınca unutulsun
BASLIK = "Zamanda Yolculuk (Time Travel)"
OTURUM = "--oturum" in sys.argv[1:]
BURASI = Path(__file__).resolve().parent
SAYFA = BURASI / "arayuz" / "index.html"
KIMLIK = "zamanda-yolculuk"
MUZIK = {".mp3", ".ogg", ".oga", ".opus", ".flac", ".wav", ".m4a", ".aac"}
VIDEO = {".mp4", ".webm", ".mkv", ".ogv", ".mov", ".m4v", ".avi"}


def komut(*a, sure=3):
    try:
        c = subprocess.run(a, capture_output=True, text=True, timeout=sure, env=ILK_ORTAM)
        return c.returncode, c.stdout, c.stderr
    except (OSError, subprocess.TimeoutExpired) as h:
        return 1, "", str(h)


def ikon_png(ad):
    if not ad:
        return ""
    ikon = QIcon(ad) if ad.startswith("/") else QIcon.fromTheme(re.sub(r"\.(png|svg|xpm)$", "", ad))
    if ikon.isNull() and not ad.startswith("/"):
        for u in ("png", "svg", "xpm"):
            y = Path("/usr/share/pixmaps") / f"{ad}.{u}"
            if y.exists():
                ikon = QIcon(str(y))
                break
    return png(ikon.pixmap(64, 64))


def png(resim):
    if resim.isNull():
        return ""
    veri = QByteArray()
    b = QBuffer(veri)
    b.open(QIODevice.OpenModeFlag.WriteOnly)
    resim.save(b, "PNG")
    return "data:image/png;base64," + base64.b64encode(veri.data()).decode()


def soluk(veri):
    """Resmin görünen yeri neredeyse yalnız beyaz mı?"""
    r = QImage.fromData(base64.b64decode(veri.split(",", 1)[-1]))
    n = [r.pixelColor(x, y) for x in range(0, r.width(), 2) for y in range(0, r.height(), 2)] if not r.isNull() else []
    g = [c for c in n if c.alpha() > 60]
    return not g or sum(c.lightness() > 215 for c in g) > .9 * len(g)


def masa_ikon(o):
    """Masaüstündeki öğenin ikonu; resimlerin küçük görüntüsü."""
    if o["tur"] != "dosya":
        return ikon_png(o["ikon"]) or (ikon_png("text-html") if o["tur"] == "bag" else "")
    y = masaustu.bul(o["id"])
    if not y:
        return ""
    if y.suffix.lower() in masaustu.RESIM and y.is_file() and y.stat().st_size < 30_000_000:
        r = QImageReader(str(y))
        r.setAutoTransform(True)
        b = r.size()
        if b.isValid() and b.width() * b.height() < 80_000_000:
            r.setScaledSize(b.scaled(64, 64, Qt.AspectRatioMode.KeepAspectRatio))
            i = r.read()
            if not i.isNull():
                return png(i)
    t = QMimeDatabase().mimeTypeForFile(str(y))
    return ikon_png(t.iconName()) or ikon_png(t.genericIconName())


# ---------------------------------------------------------------- bilgisayar bilgisi
def ilk_satir(yol, bas):
    try:
        for s in Path(yol).read_text(errors="replace").splitlines():
            if s.startswith(bas):
                return s.split(":" if ":" in s else "=", 1)[1].strip().strip('"')
    except OSError:
        pass
    return ""


def gb(b):
    return f"{b / 2**30:.1f}".replace(".", ",") + " GB"


def ekran_karti():
    k, c, _ = komut("lspci")
    l = [s.split(": ", 1)[1] for s in c.splitlines()
         if re.search(r"VGA|3D controller|Display controller", s) and ": " in s]
    return " + ".join(re.sub(r"\s*\(rev \w+\)$", "", s) for s in l)


def bilgi():
    yok = "Bilinmiyor"
    bellek = ilk_satir("/proc/meminfo", "MemTotal")
    disk = shutil.disk_usage("/")
    oturum = os.environ.get("XDG_SESSION_TYPE", "")
    x = " (XWayland var)" if oturum == "wayland" and os.environ.get("DISPLAY") else ""
    return [["Bilgisayar", [
        ["İşletim sistemi", ilk_satir("/etc/os-release", "PRETTY_NAME") or platform.system()],
        ["Çekirdek", platform.release()],
        ["İşlemci", ilk_satir("/proc/cpuinfo", "model name") or yok],
        ["Çekirdek sayısı", str(os.cpu_count() or yok)],
        ["Bellek", gb(int(bellek.split()[0]) * 1024) if bellek else yok],
        ["Ekran kartı", ekran_karti() or yok],
        ["Disk", f"{gb(disk.free)} boş, toplam {gb(disk.total)}"],
        ["Masaüstü", os.environ.get("XDG_CURRENT_DESKTOP") or yok],
        ["Oturum", (oturum.capitalize() or yok) + x],
    ]]]


# ---------------------------------------------------------------- çalışan programlar
def coz(birim):
    """systemd birim adındaki \\x2d gibi kaçışları açar."""
    return re.sub(r"\\x([0-9a-f]{2})", lambda m: chr(int(m[1], 16)), birim)


def kacir(ad):
    return "".join(c if c.isascii() and (c.isalnum() or c in "_.") else
                   "".join(f"\\x{b:02x}" for b in c.encode()) for c in ad)


def birimden(birim, kimlikler):
    """app-flatpak-com.discordapp.Discord-123.scope -> com.discordapp.Discord"""
    govde = coz(re.sub(r"\.(scope|service)$", "", birim))[len("app-"):]
    for k in kimlikler:  # uzundan kısaya sıralı
        if re.search(rf"(^|-){re.escape(k)}($|[-@])", govde):
            return k
    return None


def calisanlar(prog):
    k, c, _ = komut("systemctl", "--user", "list-units", "--type=scope,service",
                    "--state=running", "--plain", "--no-legend", "--full", "app-*")
    if k:
        return []
    birimler = [s.split()[0] for s in c.splitlines() if s.split()]
    kimlikler = sorted(prog, key=len, reverse=True)
    bulunan = {}
    for b in birimler:
        kim = birimden(b, kimlikler)
        if kim and kim != KIMLIK:
            bulunan.setdefault(kim, []).append(b)
    if not bulunan:
        return []
    k, c, _ = komut("systemctl", "--user", "show", "-p", "Id,ActiveEnterTimestampMonotonic",
                    *[b for l in bulunan.values() for b in l])
    zaman = {}
    for blok in c.split("\n\n"):
        d = dict(s.split("=", 1) for s in blok.splitlines() if "=" in s)
        if d.get("Id"):
            zaman[d["Id"]] = int(d.get("ActiveEnterTimestampMonotonic") or 0) / 1e6
    simdi = time.clock_gettime(time.CLOCK_MONOTONIC)
    return [{"id": kim, "ad": prog[kim]["ad"], "birim": coz(l[0]), "birimler": l,
             "arka": all("@autostart" in b for b in l),
             "sure": max(0, simdi - min(zaman.get(b) or simdi for b in l))}
            for kim, l in bulunan.items()]


def dugme_boya(renk):
    """Gerçek pencerelerin köşe düğmeleri: gri yerine seçilen renk. Renk yoksa asıl düğmeler döner."""
    ad = "themes/ZamandaYolculuk"
    asil, yeni, im = Path(__file__).resolve().parent / "oturum/paylas" / ad, sistem.VERI / "paylas" / ad, sistem.VERI / "paylas/renk"
    onceki = im.read_text() if im.exists() else ""
    if onceki == renk:
        return False
    shutil.rmtree(yeni, ignore_errors=True)
    if renk:
        shutil.copytree(asil, yeni)
        c = QColor(renk)
        golge, ok = c.darker(150).rgb(), 0xFF000000 if c.lightness() > 110 else 0xFFFFFFFF
        cev = {0xFFC0C0C0: c.rgb(), 0xFF808080: golge, 0xFF000000: ok}
        for f in yeni.rglob("*.png"):
            r = QImage(str(f)).convertToFormat(QImage.Format.Format_ARGB32)
            for y in range(r.height()):
                for x in range(r.width()):
                    if (n := cev.get(r.pixel(x, y))) is not None:
                        r.setPixel(x, y, n)
            r.save(str(f))
    im.parent.mkdir(parents=True, exist_ok=True)
    im.write_text(renk)
    return True


def tema_yaz(t):
    """Gerçek pencerelerin başlık renkleri seçilen temaya uyar.

    İlk dördü temanın renkleri; varsa sonrakiler öndeki ve arkadaki başlık (zemin, yazı) ile köşe düğmeleri."""
    dug = t.pop() if isinstance(t, list) and len(t) == 9 else ""
    if not (isinstance(t, list) and len(t) in (4, 8) and re.fullmatch(r"(#[0-9a-fA-F]{6})?", str(dug)) and all(re.fullmatch(r"#[0-9a-fA-F]{6}", c) for c in t)):
        return "Geçersiz tema."
    murekkep, kagit, zemin, vurgu = t[:4]
    acik = sum(int(vurgu[i:i + 2], 16) * k for i, k in ((1, .299), (3, .587), (5, .114))) > 150
    yazi = "#000000" if acik else "#ffffff"
    dizin = os.environ.get("ZAMAN_LABWC")
    if not dizin:
        return "Tema klasörü yok."
    on, ony, arka, arkay = t[4:] or (vurgu, yazi, kagit, murekkep)
    m = f"""window.active.title.bg.color: {on}
window.active.label.text.color: {ony}
window.inactive.title.bg.color: {arka}
window.inactive.label.text.color: {arkay}
window.active.border.color: {murekkep}
window.inactive.border.color: {murekkep}
menu.items.bg.color: {kagit}
menu.items.text.color: {murekkep}
menu.items.active.bg.color: {vurgu}
menu.items.active.text.color: {yazi}
menu.border.color: {murekkep}
osd.bg.color: {kagit}
osd.border.color: {murekkep}
osd.label.text.color: {murekkep}
"""
    if shutil.which("swaybg"):  # ikinci ekran da masaüstünün renginde olsun
        r = QImage(64, 64, QImage.Format.Format_RGB32)
        r.fill(QColor(zemin))
        r.save(str(sistem.VERI / "zemin.png"))
        sistem.tekil("zemin", "swaybg", "-m", "tile", "-i", str(sistem.VERI / "zemin.png"))
    (sistem.VERI / "tema.json").write_text(json.dumps(t[:4]))  # kilit ekranı da bu renklerde
    y = Path(dizin) / "themerc-override"
    degisti = dugme_boya(dug)
    if degisti or not y.exists() or y.read_text() != m:
        y.write_text(m)
        sistem.calistir("labwc", "--reconfigure")
    return ""


def bizim(q):
    """Masaüstünün kendisi mi? (Dosya Yöneticisi aynı programdır ama normal penceredir.)"""
    return q["app"] == KIMLIK and (not q["ad"] or q["ad"].startswith((BASLIK, "Zamanda Yolculuk, ekran ")))


def kanatmi(q):
    """Masaüstünün gerçek pencerede duran parçası mı? (Donatılar, Denetim Masası, soru kutuları…)"""
    return q["app"] == KIMLIK and q["ad"].endswith(("\u2060", "\u2061"))


def ilk_acilis():
    """Bu oturumda ilk açılış mı? (Çökünce yeniden açılırsa başlangıç programları tekrar açılmasın.)"""
    if not OTURUM:
        return False
    y = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "zamanda-acilis"
    no = f'{os.environ.get("LABWC_PID", "")} {os.environ.get("WAYLAND_DISPLAY", "")}'
    try:
        if y.read_text() == no:
            return False
    except OSError:
        pass
    y.write_text(no)
    return True


class Is(QRunnable):
    """Yavaş sistem işleri (Wi-Fi taraması gibi) pencereyi dondurmasın diye ayrı çalışır."""

    def __init__(self, kopru, no, f, a, sozluk=False):
        super().__init__()
        self.sozluk = sozluk
        self.kopru, self.no, self.f, self.a = kopru, no, f, a

    def run(self):
        try:
            c = self.f(self.a)
        except Exception as h:  # arayüz yanıtsız kalmasın
            print("sistem işi:", getattr(self.f, "__name__", self.f), repr(h), file=sys.stderr)
            c = {"hata": "Beklenmeyen bir hata oldu."} if self.sozluk \
                else "Beklenmeyen bir hata oldu."
        try:
            self.kopru.cevap.emit(self.no, json.dumps(c))
        except RuntimeError:
            pass


@pyqtClassInfo("D-Bus Interface", "org.freedesktop.Notifications")
class Bildirici(QObject):
    """Programların bildirimlerini alır: ekranda açılmaz, Bildirimler'de birikir."""
    NotificationClosed = pyqtSignal("uint", "uint")
    ActionInvoked = pyqtSignal("uint", str)

    def __init__(self, kopru):
        super().__init__(kopru)
        self.kopru, self.no = kopru, 0

    @pyqtSlot(str, "uint", str, str, str, "QStringList", "QVariantMap", int, result="uint")
    def Notify(self, ad, eski, ikon, baslik, metin, dugmeler, ek, sure):
        if not eski:
            self.no += 1
        no = eski or self.no
        duz = re.sub(r"<[^>]*>", "", metin)
        for a, b in (("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&apos;", "'"), ("&amp;", "&")):
            duz = duz.replace(a, b)
        kim = ek.get("desktop-entry") or ""
        self.kopru.bildirim.emit(json.dumps({"no": no, "ad": ad[:60], "baslik": baslik[:120],
                                             "metin": duz[:600], "kim": str(kim)}))
        return no

    @pyqtSlot("uint")
    def CloseNotification(self, no):
        self.NotificationClosed.emit(no, 3)

    @pyqtSlot(result="QStringList")
    def GetCapabilities(self):
        return ["body", "persistence"]

    @pyqtSlot(QDBusMessage)
    def GetServerInformation(self, m):
        QDBusConnection.sessionBus().send(
            m.createReply(["Zamanda Yolculuk", "zamanda-yolculuk", SURUM, "1.2"]))

    def basla(self):
        d = QDBusConnection.sessionBus()
        return d.registerObject("/org/freedesktop/Notifications", self,
                                QDBusConnection.RegisterOption.ExportAllSlots
                                | QDBusConnection.RegisterOption.ExportAllSignals) \
            and d.registerService("org.freedesktop.Notifications")


class MedyaIsi(QRunnable):
    def __init__(self, kopru, tus):
        super().__init__()
        self.kopru, self.tus = kopru, tus

    def run(self):
        d = self.kopru.calar.values()
        if sistem.medya(self.tus, "cal" if "cal" in d else "dur" if "dur" in d else ""):
            self.kopru.medyaTus.emit(self.tus)


@pyqtClassInfo("D-Bus Interface", "tr.zamanda.Masaustu")
class Masaustu(QObject):
    """Klavye kısayolları masaüstüne buradan seslenir."""

    def __init__(self, kopru):
        super().__init__(kopru)
        self.kopru = kopru

    @pyqtSlot()
    def Goster(self):
        self.kopru.masaustu_goster()

    @pyqtSlot()
    def Dosyalar(self):
        self.kopru.fmAc("")

    @pyqtSlot()
    def Ucbirim(self):
        self.kopru.tekAc("uc", "")

    @pyqtSlot()
    def Calistir(self):
        self.kopru.tekAc("cali", "")

    @pyqtSlot()
    def Pano(self):
        self.kopru.tekAc("pano", "")

    @pyqtSlot()
    def Ara(self):
        self.kopru.tekAc("bul", "")

    @pyqtSlot()
    def Klavye(self):
        self.kopru.tekAc("ekl", "")

    @pyqtSlot(int)
    def Bosta(self, bos):
        self.kopru.yap.emit(json.dumps({"is": "bosta", "bos": bos}))

    @pyqtSlot(int)
    def Makro(self, no):
        self.kopru.makro_no(no)

    @pyqtSlot(str)
    def Tus(self, tus):
        """Ses ve parlaklık tuşları: işi yapar, ekranda küçük göstergeyi açar."""
        self.kopru.tusBas.emit(tus)

    @pyqtSlot()
    def Duzen(self):
        """Alt+Shift: öteki klavye düzeni."""
        self.kopru.tusBas.emit("duzen")

    @pyqtSlot()
    def Islemler(self):
        self.kopru.yap.emit(json.dumps({"is": "islem"}))

    @pyqtSlot()
    def Zorla(self):
        """Ctrl+Alt+Delete menüsünden: öndeki programı zorla kapatmayı sorar."""
        q = next((q for q in self.kopru.pen.liste() if q["onde"]), None) if self.kopru.pen else None
        q = None if q and (bizim(q) or q["app"] == KIMLIK) else q
        self.kopru.yap.emit(json.dumps({"is": "zorla", "no": q["no"] if q else 0, "ad": q["ad"] if q else ""}))

    @pyqtSlot()
    def Guc(self):
        """Bilgisayarın güç düğmesi: kapatmaz, "Bilgisayarı Kapat" penceresini açar."""
        self.kopru.yap.emit(json.dumps({"is": "guc"}))

    @pyqtSlot(str)
    def Medya(self, tus):
        if tus in sistem.MEDYA:
            self.kopru.isler.start(MedyaIsi(self.kopru, tus))

    def basla(self):
        d = QDBusConnection.sessionBus()
        if not d.registerObject("/", self, QDBusConnection.RegisterOption.ExportAllSlots):
            return False
        ad = "tr.zamanda.Masaustu"
        for i in range(20):
            if d.registerService(ad):
                return True
            no = d.interface().servicePid(ad).value()
            if not self.eski_kopya(no):
                print(f"Kısayollar başka bir programda: {no}", file=sys.stderr, flush=True)
                return False
            print(f"Eski oturumdan kalan kopya kapatılıyor: {no}", file=sys.stderr, flush=True)
            try:
                os.kill(no, signal.SIGTERM if i < 8 else signal.SIGKILL)
            except OSError:
                pass
            time.sleep(.1)
        return False

    @staticmethod
    def eski_kopya(no):
        """Adı tutan, kapanmış bir oturumdan kalan bizim program mı? (açık öteki oturuma dokunulmaz)"""
        try:
            k = Path(f"/proc/{no}/cmdline").read_bytes().split(b"\0")
            o = dict(x.split(b"=", 1) for x in Path(f"/proc/{no}/environ").read_bytes().split(b"\0") if b"=" in x)
        except (OSError, TypeError, ValueError):
            return False
        if no == os.getpid() or b"--oturum" not in k or not any(x.endswith(b"zaman.py") for x in k):
            return False
        w = o.get(b"WAYLAND_DISPLAY", b"").decode()
        if w == os.environ.get("WAYLAND_DISPLAY"):
            return True
        s = socket.socket(socket.AF_UNIX)
        try:
            s.connect(w if w.startswith("/") else os.path.join(os.environ.get("XDG_RUNTIME_DIR", ""), w))
            return False
        except OSError:
            return True
        finally:
            s.close()


# ---------------------------------------------------------------- arayüzle konuşan köprü
class Kopru(QObject):
    degisti = pyqtSignal(str)
    cevap = pyqtSignal(int, str)
    pencere = pyqtSignal(str)
    bildirim = pyqtSignal(str)
    masaDegisti = pyqtSignal(str)
    ilerleme = pyqtSignal(int, str)
    tepsi = pyqtSignal(str)
    pano = pyqtSignal(str)
    medyaTus = pyqtSignal(str)
    menuSec = pyqtSignal(str, int)
    tusBas = pyqtSignal(str)
    acilanlar = pyqtSignal(object)
    simge = pyqtSignal(int, int, int, int)
    yap = pyqtSignal(str)
    ucCikti = pyqtSignal(int, str)
    ucBitti = pyqtSignal(int, int)

    def __init__(self, pencere):
        super().__init__(pencere)
        self.p = pencere
        self.prog = programlar.tara()
        self.ikon = {}
        self.surecler = []
        self.isler = QThreadPool(self)
        self.pen = self.rad = self.rad_prf = None
        self.makro, self.yazilan, self.pen_ikon = [], 0, {}
        self.btd, self.btd_s = {"acik": False}, None
        self.calar, self.uc, self.uc_no = {}, {}, 0
        self.panolar, self.pano_acik, self.pano_ham = [], True, b""
        self.tepsi_liste, self.tepsi_s, self.pano_s = "[]", None, None
        if OTURUM:
            self.tepsi_basla()
            self.pano_basla()
            self.pen = pencereler.Pencereler(self.pencere_degisti)
            if not self.pen.basla():
                print("Açık pencereler izlenemiyor.", file=sys.stderr)
                self.pen = None
            self.bildirici = Bildirici(self)
            if not self.bildirici.basla():
                print("Bildirimler alınamıyor.", file=sys.stderr)
            self.kisayol = Masaustu(self)
            if not self.kisayol.basla():
                print("Klavye kısayolları alınamadı.", file=sys.stderr, flush=True)

    def pencere_degisti(self, l):
        on = next((q for q in l if q["onde"]), None)
        if on and on["ad"] != "Ekran Klavyesi":
            self.yazilan = on["no"]
        l = [q for q in l if not bizim(q)]
        for q in l:
            q["ad"], q["prog"] = q["ad"][:200], self.program_bul(q["app"])
            if not q["prog"] and q["app"] != KIMLIK:
                q["img"] = self.pencere_ikonu(q["app"])
        self.acilanlar.emit(l)
        try:
            self.pencere.emit(json.dumps(l))
        except RuntimeError:
            pass

    def program_bul(self, app):
        """Pencerenin app_id'sinden programı bulur (ikonu için)."""
        if app in self.prog:
            return app
        a = app.lower()
        for k, p in self.prog.items():
            if a and a in (k.lower(), p["sinif"].lower(), k.lower().split(".")[-1], p.get("pencere")):
                return k
        return ""

    def pencere_ikonu(self, app):
        """Kısayolu olmayan pencerenin simgesi: temada aynı adla ya da Steam'in kendi klasöründe."""
        if app not in self.pen_ikon:
            v = ikon_png(app) if re.fullmatch(r"[\w.-]{2,120}", app or "") else ""
            m = re.fullmatch(r"steam_app_(\d+)", app or "")
            if m and not v:
                v = ikon_png("steam_icon_" + m[1]) or next(
                    (r for r in map(ikon_png, ekler.steam_resmi(m[1])) if r), "")
            self.pen_ikon[app] = v
        return self.pen_ikon[app]

    @pyqtSlot(int, str, str)
    def istek(self, no, tur, arg):
        f = sistem.ISLER.get(tur)
        a = json.loads(arg)
        if OTURUM and tur.startswith("tepsi_"):
            self.tepsi_sor(no, tur[6:], a)
            return
        if OTURUM and tur.startswith("pano_"):
            self.cevap.emit(no, json.dumps(self.pano_is(tur[5:], a)))
            return
        if tur == "calistir":
            self.cevap.emit(no, json.dumps(self.calistir(str(a))))
            return
        if tur == "dil_yaz":
            h = dil.yaz(a)
            if not h:
                self.yap.emit(json.dumps({"is": "dil"}))
                if OTURUM:  # sağ tık ve Ctrl+Alt+Delete menüleri
                    sistem.labwc_yaz()
                    sistem.calistir("labwc", "--reconfigure")
            self.cevap.emit(no, json.dumps(h))
            return
        if OTURUM and tur in sistem.OTURUM_ISLER:
            f = sistem.OTURUM_ISLER[tur]
        elif OTURUM and tur == "oturum":
            f = sistem.oturum
        elif OTURUM and tur == "tema":
            f = tema_yaz
        elif tur == "d_durdur":  # kopyalama sürerken sıraya girmesin
            self.cevap.emit(no, json.dumps(dosyalar.durdur()))
            return
        elif tur == "d_aktar":
            f = self.aktar
        elif tur in genel.ISLER:
            f = genel.ISLER[tur]
        elif OTURUM and tur == "zorla":
            f = self.zorla
        elif tur.startswith("btd_"):
            self.cevap.emit(no, json.dumps(self.btd_is(tur[4:], a)))
            return
        elif OTURUM and tur == "acilis":
            f = ekler.acilis
        elif OTURUM and tur == "acilis_basla":
            f = self.acilis_basla
        elif tur == "d_ac":
            f = self.dosya_ac
        elif tur == "d_zip":
            f = self.zipla
        elif tur == "d_ac_arsiv":
            f = self.arsiv_ac
        elif tur == "d_bicim":
            f = bicim.bilgi
        elif tur == "d_diskler":
            f = bicim.liste
        elif tur == "d_bicimle":
            f = bicim.bicimle
        elif tur == "birlikte_ac":
            p = self.prog.get(str(a["id"])) or programlar.tara().get(str(a["id"]))
            y = Path(str(a["yol"]))
            self.cevap.emit(no, json.dumps(
                self.surec(["gio", "launch", p["yol"], str(y)], str(a["id"])) if p and y.is_file()
                else "Program ya da dosya bulunamadı."))
            return
        elif OTURUM and tur == "makro_dene":
            self.makro_calis(a)
            self.cevap.emit(no, json.dumps(""))
            return
        elif OTURUM and tur == "ekl_tus":
            self.ekl_tus(no, a)
            return
        elif OTURUM and tur in gunluk.OTURUM_ISLER:
            f = gunluk.OTURUM_ISLER[tur]
        elif tur in gunluk.ISLER:
            f = gunluk.ISLER[tur]
        elif tur == "klasor_sec":
            ana = next((w for w in self.p.tekler.values() if w.isActiveWindow()), self.p)
            ilk = str(a.get("ilk") or "")
            self.cevap.emit(no, json.dumps(QFileDialog.getExistingDirectory(
                ana, dil.t(str(a["baslik"])[:80]), ilk if os.path.isdir(ilk) else str(Path.home()))))
            return
        elif tur == "secilen":
            if isinstance(a, dict):  # dosyanın kendisi
                self.cevap.emit(no, json.dumps(SECILEN.get(str(a.get("ad")), "")))
                return
            y = SECILEN.get(str(a))
            k = str(Path(y).parent) if y else ""
            ev = str(Path.home())
            self.cevap.emit(no, json.dumps("~" + k[len(ev):] if k == ev or k.startswith(ev + "/") else k))
            return
        elif tur == "pdf":
            self.pdf_yap(no, a)
            return
        elif tur == "baglanti":
            self.cevap.emit(no, json.dumps(self.xdg_ac(str(a)) if str(a).startswith("mailto:") else "Açılamadı."))
            return
        elif tur.startswith("rad_"):
            self.radyo_is(no, tur[4:], a)
            return
        elif OTURUM and tur in yeni.OTURUM_ISLER:
            if tur == "fare_yaz":
                QApplication.setDoubleClickInterval(yeni.cift_sure(a))
            f = yeni.OTURUM_ISLER[tur]
        elif tur in yeni.ISLER:
            f = yeni.ISLER[tur]
        elif tur in guncelle.ISLER:
            f = guncelle.ISLER[tur]
        elif tur in dosyalar.ISLER:
            f = dosyalar.ISLER[tur]
        if not f:
            self.cevap.emit(no, json.dumps("Bu işlem burada yapılamaz."))
        else:
            self.isler.start(Is(self, no, f, a, tur.startswith("d_")
                                or tur in yeni.SOZLUK or tur in gunluk.SOZLUK or tur in ("wifi", "bt", "wifi_baglan", "yazici", "ekranlar", "klavye", "duzen", "duzen_degis", "gun_bak", "gun_durum")))

    # ------------------------------------------------------------ makro ve ekran klavyesi
    def makro_no(self, no):
        m = next((m for m in sistem.oku("makro.json") or [] if m.get("no") == no), None)
        if m:
            self.makro_calis(m)

    def makro_calis(self, m):
        """Adımları sırayla yapar; bir makro sürerken ikincisi başlamaz."""
        if self.makro:
            return
        self.makro = list(m.get("adim", []))
        QTimer.singleShot(450, self.makro_adim)  # kısayolun tuşları bırakılsın

    def makro_adim(self, *_):
        if not self.makro:
            return
        q = self.makro.pop(0)
        t, v, bekle = q.get("t"), q.get("v"), 60
        if t == "ac" and isinstance(v, dict):
            if v.get("ger"):
                self.ac(str(v["ger"]))
            else:
                self.anaYap(json.dumps({"is": "ac", "k": v.get("k")}))
            bekle = 1800
        elif t == "bekle":
            bekle = max(0, min(60000, int(float(v or 1) * 1000)))
        elif t in ("yaz", "tus") and shutil.which("wtype"):
            k = gunluk.yaz_komut(v) if t == "yaz" else gunluk.tus_komut(v)
            if k:
                s = QProcess(self)
                s.finished.connect(lambda *_: (s.deleteLater(), self.makro_sonra(80)))
                s.start(k[0], k[1:])
                return
        self.makro_sonra(bekle)

    def makro_sonra(self, ms):
        if self.makro:
            QTimer.singleShot(ms, self.makro_adim)

    def ekl_tus(self, no, a):
        """Ekran klavyesinin tuşu: önce yazılan pencere öne alınır, sonra tuş ona gönderilir."""
        k = gunluk.tus_komut(a)
        if not k:
            self.cevap.emit(no, json.dumps("Bilinmeyen tuş."))
            return
        if not self.pen or not any(q["no"] == self.yazilan for q in self.pen.liste()):
            self.cevap.emit(no, json.dumps("Önce yazacağın pencereye tıkla."))
            return
        onde = any(q["no"] == self.yazilan and q["onde"] for q in self.pen.liste())
        if not onde:
            self.pen.yap(self.yazilan, "ac")
        QTimer.singleShot(5 if onde else 180, lambda: self.isler.start(Is(self, no, gunluk.wtype, k)))

    # ------------------------------------------------------------ dosya kaydetme, PDF, radyo
    def yer_sor(self, ad, baslik="Farklı kaydet"):
        """Kaydedilecek yeri sorar; türüne göre Belgeler, Resimler, Müzik ya da Videolar açılır."""
        ad = re.sub(r'[/\\\x00-\x1f]', " ", str(ad)).strip()[:150] or "Adsız"
        u, s = Path(ad).suffix.lower(), QStandardPaths.StandardLocation
        k = Path(QStandardPaths.writableLocation(
            s.PicturesLocation if u in (".png", ".jpg") else s.MusicLocation
            if u in (".wav", ".mp3", ".ogg") else s.DocumentsLocation))
        k = k if k.is_dir() else Path.home()
        ana = next((w for w in self.p.tekler.values() if w.isActiveWindow()), self.p)
        yol, _ = QFileDialog.getSaveFileName(ana, dil.t(baslik), str(k / ad), f"{u[1:].upper() or 'Dosya'} (*{u})")
        return Path(yol + (u if yol and not Path(yol).suffix else "")) if yol else None

    @pyqtSlot(str, str, result=str)
    def dosyaKaydet(self, ad, veri):
        y = self.yer_sor(ad)
        if not y:
            return "Kaydedilmedi."
        try:
            y.write_bytes(base64.b64decode(veri))
        except OSError as h:
            return f"Kaydedilemedi: {h.strerror}"
        return f"Kaydedildi: {y.name}"

    @pyqtSlot(str, str, result=str)
    def yedekDisa(self, ad, veri):
        y = self.yer_sor(ad, "Yedeğin aktarılacağı yeri seçin")
        if not y:
            return "Aktarılmadı."
        try:
            y.write_bytes(base64.b64decode(veri))
        except OSError as h:
            return f"Aktarılamadı: {h.strerror}"
        return f"Dışa aktarıldı: {y}"

    def pdf_yap(self, no, a):
        """Belgeyi betiği ve interneti kapalı ayrı bir sayfada açıp PDF'e çevirir."""
        yaz = bool(a.get("yazdir"))
        if yaz and not shutil.which("lp"):
            self.cevap.emit(no, json.dumps(sistem.eksik("cups-client")))
            return
        d = Path(tempfile.mkdtemp(prefix="zamanda-"))
        y = d / "belge.pdf" if yaz else self.yer_sor(a["ad"])
        if not y:
            shutil.rmtree(d, ignore_errors=True)
            self.cevap.emit(no, json.dumps("Kaydedilmedi."))
            return
        (d / "belge.html").write_text(a["html"], encoding="utf-8")
        prf = QWebEngineProfile(self)
        s = QWebEnginePage(prf, self)
        s.settings().setAttribute(QWebEngineSettings.WebAttribute.JavascriptEnabled, False)
        s.settings().setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, False)

        def bitti(yol, oldu):
            h = "" if oldu else "PDF yapılamadı."
            if yaz and oldu:
                h = sistem.yazdir(yol) or "Yazıcıya gönderildi."
            self.cevap.emit(no, json.dumps(h or f"Kaydedildi: {y.name}"))
            shutil.rmtree(d, ignore_errors=True)
            s.deleteLater()
            QTimer.singleShot(1000, prf.deleteLater)

        s.pdfPrintingFinished.connect(bitti)
        s.loadFinished.connect(lambda o: s.printToPdf(str(y)) if o else bitti("", False))
        s.load(QUrl.fromLocalFile(str(d / "belge.html")))

    def radyo_is(self, no, is_, a):
        """Radyo, masaüstü sayfasından ayrı ve bizim işlevlerimize erişemeyen bir sayfada çalar."""
        if is_ == "dur":
            if self.rad:
                self.rad.setHtml("")
                self.rad.deleteLater()
                self.rad = None
            self.cevap.emit(no, json.dumps(""))
            return
        if is_ == "cal":
            if not re.match(r"https?://\S+$", str(a["src"])):
                self.cevap.emit(no, json.dumps("Geçersiz adres."))
                return
            if not self.rad:
                self.rad_prf = self.rad_prf or QWebEngineProfile(self)
                self.rad = QWebEnginePage(self.rad_prf, self)
                w = QWebEngineSettings.WebAttribute
                self.rad.settings().setAttribute(w.PlaybackRequiresUserGesture, False)
                self.rad.settings().setAttribute(w.LocalContentCanAccessRemoteUrls, True)
            self.rad.setHtml('<audio id=r autoplay></audio><script>r.volume=%s;r.src=%s;'
                             'r.play().catch(()=>{})</script>' % (
                                 float(a["ses"]), json.dumps(a["src"]).replace("<", "\\u003c")),
                             QUrl("http://zamanda.invalid/"))
            self.cevap.emit(no, json.dumps(""))
            return
        if not self.rad:
            self.cevap.emit(no, json.dumps("kapali"))
        elif is_ == "ses":
            self.rad.runJavaScript(f"r.volume={max(0.0, min(1.0, float(a)))}")
            self.cevap.emit(no, json.dumps(""))
        else:
            self.rad.runJavaScript("r.error?'hata':r.readyState>2&&!r.paused?'caliyor':'bekliyor'",
                                   lambda v: self.cevap.emit(no, json.dumps(v or "bekliyor")))

    def aktar(self, a):
        return dosyalar.aktar(a, self.ilerleme.emit)

    def zipla(self, a):
        return dosyalar.zipla(a, self.ilerleme.emit)

    def arsiv_ac(self, a):
        return dosyalar.arsiv_ac(a, self.ilerleme.emit)

    # ------------------------------------------------------------ tepsi (ayrı süreç: tepsi.py)
    def tepsi_basla(self):
        self.tepsi_s = QProcess(self)
        self.tepsi_s.setProcessChannelMode(QProcess.ProcessChannelMode.ForwardedErrorChannel)
        self.tepsi_s.readyReadStandardOutput.connect(self.tepsi_oku)
        self.tepsi_s.start(os.environ.get("ZAMAN_PY", "/usr/bin/python3"), [str(BURASI / "tepsi.py")])

    def tepsi_oku(self):
        while self.tepsi_s.canReadLine():
            try:
                o = json.loads(bytes(self.tepsi_s.readLine()))
            except ValueError:
                continue
            if isinstance(o, list):
                self.tepsi_liste = json.dumps([self.tepsi_oge(q) for q in o])
                self.tepsi.emit(self.tepsi_liste)
            elif "no" in o:
                self.cevap.emit(o["no"], json.dumps(o["c"]))
            elif o.get("hata"):
                print("Tepsi:", o["hata"], file=sys.stderr)

    def tepsi_oge(self, q):
        img, ad = q["img"], q["ikon"]
        if ad and q["yol"] and not ad.startswith("/"):  # programın kendi ikon klasörü
            for u in ("png", "svg"):
                y = next(iter(sorted(Path(q["yol"]).glob(f"**/{ad}.{u}"), reverse=True)), None) \
                    if re.fullmatch(r"[\w.+-]+", ad) else None
                if y:
                    img = ikon_png(str(y))
                    break
        img = img or ikon_png(ad) or q["pix"]
        # Electron programları tepside "Claude_status_icon_1" diye görünür
        kisa = [re.sub(r"_status_icon_\d+$", "", str(q[x])) for x in ("kim", "ad")]
        kim = self.program_bul(kisa[0]) or self.program_bul(kisa[1])
        if not kim:
            kim = next((k for k, p in self.prog.items() if p["ad"].lower() == q["ad"].lower()), "")
        if kim and (not img or soluk(img)):  # koyu panel için çizilmiş beyaz simge burada görünmez
            i = self.prog[kim]["ikon"]
            img = self.ikon.get(i) or ikon_png(i) or img
        return {"id": q["id"], "ad": self.prog[kim]["ad"] if kim else kisa[1], "ipucu": q["ipucu"],
                "img": img, "prog": kim}

    def tepsi_sor(self, no, is_, a):
        if not self.tepsi_s or self.tepsi_s.state() != QProcess.ProcessState.Running:
            self.cevap.emit(no, json.dumps("Tepsi çalışmıyor."))
            return
        o = {"no": no, "is": is_, "id": a["id"] if isinstance(a, dict) else a}
        if isinstance(a, dict):
            o["oge"] = a["no"]
        self.tepsi_s.write((json.dumps(o) + "\n").encode())

    @pyqtSlot()
    def tepsiAl(self):
        self.tepsi.emit(self.tepsi_liste)

    # ------------------------------------------------------------ pano (yalnız bellekte tutulur)
    def pano_basla(self):
        if not shutil.which("wl-paste"):
            return
        # parola yöneticilerinin "gizli" dediği kopyalar alınmaz
        betik = ('[ "$CLIPBOARD_STATE" = sensitive ] && exit 0; '
                 'wl-paste -l 2>/dev/null | grep -qi passwordmanager && exit 0; '
                 'head -c 200001; printf "\\0"')
        sistem.tekil("pano")  # çökme sonrası eskisi kalmasın
        self.pano_s = QProcess(self)
        self.pano_s.started.connect(lambda: sistem.tekil_yaz("pano", self.pano_s.processId()))
        self.pano_s.readyReadStandardOutput.connect(self.pano_oku)
        self.pano_s.start("wl-paste", ["-t", "text", "-w", "sh", "-c", betik])

    def pano_oku(self):
        *l, self.pano_ham = (self.pano_ham + bytes(self.pano_s.readAllStandardOutput())).split(b"\0")
        for v in l:
            t = v.decode(errors="replace")
            if self.pano_acik and t.strip() and len(v) <= 200000:
                self.panolar = [t] + [q for q in self.panolar if q != t][:19]
        self.pano.emit(json.dumps(self.panolar))

    def pano_is(self, is_, a):
        if is_ == "liste":
            return self.panolar
        if is_ == "sil":
            self.panolar = [] if a is None else [q for q in self.panolar if q != a]
            self.pano.emit(json.dumps(self.panolar))
        elif is_ == "tut":
            self.pano_acik = bool(a)
        elif is_ == "oku":
            return komut("wl-paste", "-n", "-t", "text")[1]
        elif is_ == "yaz":
            try:
                s = subprocess.Popen(["wl-copy"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL, env=ILK_ORTAM, start_new_session=True)
                s.stdin.write(str(a).encode())
                s.stdin.close()
            except FileNotFoundError:
                return sistem.eksik("wl-clipboard")
            except OSError as h:
                return str(h)
        return ""

    # ------------------------------------------------------------ çalıştır ve uçbirim
    def calistir(self, t):
        """Çalıştır penceresine yazılan komut, yol ya da adres."""
        t = t.strip()
        if re.match(r"(https?://|www\.)\S+$", t):
            return self.xdg_ac(t if "://" in t else "https://" + t)
        y = Path(t).expanduser()
        if t[:1] in "/~" and y.is_dir():
            if OTURUM:
                self.fmAc(str(y))
                return ""
            return self.xdg_ac(str(y))
        if t[:1] in "/~" and y.is_file() and not os.access(y, os.X_OK):
            return self.xdg_ac(str(y))
        try:
            k = shlex.split(t)
        except ValueError:
            return "Tırnaklar eksik, komutu denetle."
        k[0] = str(Path(k[0]).expanduser()) if k[0].startswith("~") else k[0]
        if not shutil.which(k[0], path=ILK_ORTAM.get("PATH")):
            return f"“{k[0]}” bulunamadı. Adını doğru yazdığından emin ol."
        return self.surec(k, Path(k[0]).name)

    @pyqtSlot(int, str, int, int, result=int)
    def ucAc(self, tek, kom, kol, sat):
        self.uc_no += 1
        no = self.uc_no
        try:
            u = ucbirim.Ucbirim(
                kom, kol, sat, ILK_ORTAM,
                lambda v: self.ucCikti.emit(no, base64.b64encode(v).decode()),
                lambda kod: (self.uc.pop(no, None), self.ucBitti.emit(no, kod)))
        except OSError as h:
            print("uçbirim:", h, file=sys.stderr)
            return 0
        u.tek = tek
        self.uc[no] = u
        return no

    @pyqtSlot(int, str)
    def ucYaz(self, no, v):
        if no in self.uc:
            self.uc[no].yaz(v.encode())

    @pyqtSlot(int, int, int)
    def ucBoy(self, no, kol, sat):
        if no in self.uc:
            self.uc[no].boy(kol, sat)

    @pyqtSlot(int)
    def ucKapat(self, no):
        u = self.uc.pop(no, None)
        if u:
            u.kapat()

    def uc_kapat(self, tek=None):
        """Penceresi kapanan (ya da hepsi) uçbirimleri bitirir."""
        for no in [n for n, u in self.uc.items() if tek is None or u.tek == tek]:
            self.ucKapat(no)

    @pyqtSlot(str, str)
    def calarDurum(self, tip, d):
        self.calar[tip] = d

    @pyqtSlot(int, int, int, int)
    def simgeden(self, x, y, en, boy):
        """Bir simge açıldı: penceresi gelince çerçeve buradan büyüyecek."""
        self.simge.emit(x, y, en, boy)

    @pyqtSlot(str, str)
    def tekAc(self, uygulama, arg):
        if uygulama in TEKLER:
            QTimer.singleShot(0, lambda: self.p.tek_ac(uygulama, arg))

    @pyqtSlot(str)
    def anaYap(self, o):
        """Ayrı penceredeki bir uygulama masaüstünden iş ister (Çalıştır'dan Yılan açmak gibi)."""
        self.yap.emit(o)

    @pyqtSlot(str)
    def kanat(self, j):
        self.p.kanatlar.yap(json.loads(j))

    @pyqtSlot(str, str)
    def menuAc(self, anahtar, j):
        QTimer.singleShot(0, lambda: self.p.menu_ac(anahtar, json.loads(j)))

    def dosya_ac(self, a):
        """Dosyayı kendi programıyla açar; tanınmayan kısayol için önce onay ister."""
        b = dosyalar.bak_ac(a["yol"])
        if b.get("hata"):
            return b
        if b["tur"] == "program":
            if not b["guven"] and not a.get("onay"):
                return {"onay": b["komut"]}
            h = self.baslat(a["yol"], Path(a["yol"]).stem)
        else:
            h = self.xdg_ac(a["yol"])
        return {"hata": h} if h else {}

    @staticmethod
    def xdg_ac(hedef):
        try:
            subprocess.Popen(["xdg-open", hedef], env=ILK_ORTAM, cwd=Path.home(),
                             start_new_session=True, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as h:
            return str(h)
        return ""

    @pyqtSlot(str)
    def fmAc(self, yol):
        QTimer.singleShot(0, lambda: self.p.tek_ac("fm", yol))

    @pyqtSlot(int, int, int)
    def tekBoy(self, no, en, boy):
        w = self.p.tekler.get(no)
        if w and not w.isMaximized():
            w.resize(max(200, min(en, 1600)), max(140, min(boy, 1000)))

    @pyqtSlot(int)
    def fmKapat(self, no):
        w = self.p.tekler.get(no)
        if w:
            QTimer.singleShot(0, w.close)

    @pyqtSlot(result=str)
    def pencereler(self):
        if self.pen:
            self.pencere_degisti(self.pen.liste())
        return ""

    @pyqtSlot(str, str)
    def pencereYap(self, no, is_):
        if self.pen and no.isdigit():
            self.pen.yap(int(no), is_)

    def masaustu_goster(self):
        """Süper tuşu: açık pencereleri küçültür, bir daha basınca geri getirir."""
        if not self.pen:
            return
        acik = [q for q in self.pen.liste() if not bizim(q) and not kanatmi(q) and not q["kucuk"]]
        if acik:
            self.saklanan = [q["no"] for q in sorted(acik, key=lambda q: q["onde"])]
            for q in acik:
                self.pen.yap(q["no"], "kucult")
        else:
            for no in getattr(self, "saklanan", []):
                self.pen.yap(no, "ac")

    def liste(self):
        l = []
        for p in sorted(self.prog.values(), key=lambda q: q["id"]):
            if p["id"] == KIMLIK:
                continue
            if p["ikon"] not in self.ikon:
                self.ikon[p["ikon"]] = ikon_png(p["ikon"])
            l.append({k: p[k] for k in ("id", "ad", "aciklama", "grup")}
                     | {"ikon": self.ikon[p["ikon"]]})
        return l

    def masa(self):
        l = masaustu.tara()
        for o in l:
            a = (o["ikon"], "") if o["tur"] != "dosya" else (o["id"], self.degisme(o["id"]))
            if a not in self.ikon:
                self.ikon[a] = masa_ikon(o)
            o["ikon"] = self.ikon[a]
        return l

    @staticmethod
    def degisme(ad):
        y = masaustu.bul(ad)
        try:
            return y.stat().st_mtime_ns if y else 0
        except OSError:
            return 0

    def masa_tara(self):
        self.masaDegisti.emit(json.dumps(self.masa()))

    @pyqtSlot(str, bool, result=str)
    def masaAc(self, ad, onay):
        """Masaüstündeki öğeyi açar. Tanınmayan kısayol için önce onay ister."""
        y = masaustu.bul(ad)
        if ad == "." or not y:
            y = masaustu.klasor() if ad == "." else None
            if not y:
                return "Dosya bulunamadı, silinmiş ya da taşınmış olabilir."
        o = masaustu.oge(y, "tr_TR")
        if o["tur"] == "program":
            if not o["guven"] and not onay:
                return "onay"
            return self.baslat(y, y.stem)
        hedef = str(y)
        if o["tur"] == "bag":
            hedef = o["komut"].replace("$HOME", str(Path.home()))
            if not re.match(r"(https?|file|trash):", hedef):
                return "Bu bağlantı türü açılamıyor."
        return self.xdg_ac(hedef)

    def yeniden_tara(self):
        yeni = programlar.tara()
        if yeni != self.prog:
            self.prog = yeni
            self.degisti.emit(json.dumps(self.liste()))

    @pyqtSlot(str, result=str)
    def ac(self, kimlik):
        """Yalnız listedeki programları açar; arayüzden komut kabul etmez."""
        p = self.prog.get(kimlik)
        if not p:
            return "Program listede yok, kaldırılmış olabilir."
        return self.baslat(p["yol"], kimlik, p["masa"])

    def zorla(self, a):
        """Donmuş programı hemen sonlandırır. a: {no: pencere} ya da {ger: program}"""
        q = next((q for q in self.pen.liste() if q["no"] == a.get("no")), None) if self.pen else None
        if q and bizim(q) or q and q["app"] == KIMLIK:
            return "Bu pencere masaüstünün parçası, zorla kapatılamaz."
        p = self.program_bul(q["app"]) if q else str(a.get("ger") or "")
        b = next((c["birimler"] for c in calisanlar(self.prog) if c["id"] == p), []) if p else []
        # Steam gibi bir programın birimi, içinden açılan oyunları da kapatmasın diye önce pencere adı denenir
        h = genel.oldur(q["app"] if q else (self.prog.get(p, {}).get("sinif") or p.split(".")[-1]),
                        [] if q and q["app"].startswith("steam_app_") else b)
        return h

    # ------------------------------------------------------------ Bluetooth ile dosya (ayrı süreç: btdosya.py)
    def btd_is(self, is_, a):
        if is_ == "durum":
            return self.btd
        if is_ == "cevap":
            if self.btd_s:
                self.btd["sor"] = None
                self.btd_s.write((json.dumps({"no": a["no"], "evet": bool(a["evet"])}) + "\n").encode())
            return ""
        if self.btd_s:
            s, self.btd_s = self.btd_s, None
            s.kill()
        self.btd = {"acik": False, "yazi": "", "yuzde": 0, "sor": None, "gelen": [], "hata": "", "bitti": False}
        if is_ == "dur":
            return ""
        if is_ == "gonder":
            l = [str(y) for y in a["l"] if Path(str(y)).is_file()]
            if not re.fullmatch(r"[0-9A-F:]{17}", str(a["mac"])) or not l:
                return "Gönderilecek dosya bulunamadı. Klasör gönderilemez, önce sıkıştırıp zip yap."
            k = ["gonder", a["mac"], *l]
        else:
            d = dosyalar.ozel_klasorler().get("DOWNLOAD")
            k = ["al", str(d if d and d.is_dir() else Path.home())]
        self.btd["acik"] = True
        s = self.btd_s = QProcess(self)
        s.readyReadStandardOutput.connect(lambda: self.btd_oku(s))
        s.finished.connect(lambda *_: self.btd_son(s))
        s.start(os.environ.get("ZAMAN_PY", "/usr/bin/python3"), [str(BURASI / "oturum/btdosya.py"), *k])
        return ""

    def btd_oku(self, s):
        while s.canReadLine():
            try:
                o = json.loads(bytes(s.readLine()))
            except ValueError:
                continue
            if s is not self.btd_s:
                continue
            t, b = o["is_"], self.btd
            if t == "hata":
                b["hata"] = sistem.eksik("bluez-obexd") if o["yazi"] == "paket" else o["yazi"]
            elif t == "ilerleme":
                b["yuzde"] = o["yuzde"]
                b["yazi"] = o["ad"] + (f' ({o["no"]}/{o["top"]})' if o["top"] > 1 else "")
            elif t == "sor":
                b["sor"] = {k: o[k] for k in ("no", "ad", "boy")}
            elif t == "geldi":
                b["gelen"].append({"ad": o["ad"], "yol": o["yol"]})
                b["yazi"], b["yuzde"] = "", 0
            elif t == "bitti":
                b["bitti"], b["yuzde"] = True, 100
            elif t == "durum":
                b["yazi"] = o["yazi"]

    def btd_son(self, s):
        if s is self.btd_s:
            self.btd_s = None
            self.btd["acik"] = False
        s.deleteLater()

    def acilis_basla(self, atla):
        """Bilgisayarın açılış listesindekileri birer birer açar; kapatılanlar ve bizim açtıklarımız hariç."""
        atla = {str(x) for x in atla or []}
        for p in ekler.acilis():
            if p["id"] not in atla:
                self.baslat(p["yol"], p["id"])
                time.sleep(1)
        return ""

    def baslat(self, yol, kimlik, masa=""):
        # GNOME Ayarları gibi programlar yalnız kendi masaüstünde açılır; onlara öyle deriz
        ortam = ILK_ORTAM | ({"XDG_CURRENT_DESKTOP": masa} if masa else {})
        if not shutil.which("gio"):
            return "gio komutu bulunamadı (glib2 paketi)."
        return self.surec(["gio", "launch", str(yol)], kimlik, ortam)

    def surec(self, k, kimlik, ortam=None):
        """Programı kendi biriminde başlatır; biz kapanınca o kapanmaz."""
        ortam = ortam or ILK_ORTAM
        if shutil.which("systemd-run"):
            birim = f"app-zaman-{kacir(kimlik)}-{secrets.token_hex(4)}.scope"
            k = ["systemd-run", "--user", "--scope", "--collect", "--quiet",
                 f"--unit={birim}", "--", *k]
        try:
            s = subprocess.Popen(k, env=ortam, cwd=Path.home(), start_new_session=True,
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL)
        except OSError as h:
            return str(h)
        self.surecler = [q for q in self.surecler if q.poll() is None] + [s]
        try:  # hemen hata verdiyse söyle
            return "Program başlatılamadı." if s.wait(0.25) else ""
        except subprocess.TimeoutExpired:
            return ""

    @pyqtSlot(result=str)
    def calisan(self):
        return json.dumps(calisanlar(self.prog))

    @pyqtSlot(str, result=str)
    def bitir(self, kimlik):
        for c in calisanlar(self.prog):
            if c["id"] == kimlik:
                k, _, h = komut("systemctl", "--user", "stop", "--no-block", "--", *c["birimler"])
                return (h.strip() or "Bilinmeyen hata.") if k else ""
        return "Program artık çalışmıyor."

    @pyqtSlot(str, str, result=str)
    def yedekKaydet(self, ad, metin):
        yer = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
        yol, _ = QFileDialog.getSaveFileName(self.p, dil.t("Yedek al"), str(Path(yer) / Path(ad).name),
                                             "Yedek (*.json)")
        if not yol:
            return ""
        try:
            Path(yol).write_text(metin, encoding="utf-8")
        except OSError as h:
            return f"Kaydedilemedi: {h.strerror}"
        return f"Kaydedildi: {Path(yol).name}"

    def medya_kok(self, tip):
        s = QStandardPaths.StandardLocation
        return Path(QStandardPaths.writableLocation(
            s.MusicLocation if tip == "muzik" else s.MoviesLocation))

    @pyqtSlot(str, result=str)
    def medya(self, tip):
        kok, uz = self.medya_kok(tip), MUZIK if tip == "muzik" else VIDEO
        l = []
        if kok.is_dir() and kok.resolve() != Path.home().resolve():
            for dizin, alt, dosyalar in os.walk(kok):
                alt[:] = sorted(a for a in alt if not a.startswith("."))
                if len(Path(dizin).relative_to(kok).parts) >= 4:
                    alt.clear()
                for d in sorted(dosyalar, key=str.casefold):
                    if Path(d).suffix.lower() in uz and not d.startswith("."):
                        yol = os.path.join(dizin, d)
                        l.append({"ad": Path(d).stem, "yol": yol,
                                  "src": QUrl.fromLocalFile(yol).toString(
                                      QUrl.ComponentFormattingOption.FullyEncoded)})
                if len(l) >= 2000:
                    break
        return json.dumps(l[:2000])

    @pyqtSlot(str, result=str)
    def disaridaAc(self, yol):
        y = Path(yol).resolve()
        if not any(y.is_relative_to(self.medya_kok(t).resolve()) for t in ("muzik", "video")) \
                or y.suffix.lower() not in MUZIK | VIDEO or not y.is_file():
            return "Dosya bulunamadı."
        try:
            subprocess.Popen(["xdg-open", str(y)], env=ILK_ORTAM, start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as h:
            return str(h)
        return ""

    @pyqtSlot()
    def cik(self):
        QTimer.singleShot(0, self.p.close)


SECILEN = {}  # kullanıcının dosya penceresinde seçtikleri: ad -> yol (yalnız bellekte)


class Sayfa(QWebEnginePage):
    """Yalnız kendi sayfamız açılır; başka hiçbir adrese gidilmez."""
    kanat = False

    def acceptNavigationRequest(self, url, tur, ana):
        return url.toLocalFile() == str(SAYFA) and url.isLocalFile() or bool(self.kanat) and url.toString() == "about:blank"

    def chooseFiles(self, kip, eski, turler):
        l = super().chooseFiles(kip, eski, turler)
        for y in l:
            y = QUrl(y).toLocalFile() if y.startswith("file:") else y
            SECILEN[Path(y).name] = y
        return l

    def createWindow(self, tur):
        """Yalnız masaüstü kendi boş pencerelerini açabilir (kanat); web sayfası açılmaz."""
        a = getattr(self, "kanatlar", None)
        return a.yeni() if a else None

    def __init__(self, *a):
        super().__init__(*a)
        # Ses Kaydedici için yalnız mikrofona izin verilir; kamera, konum ve ötekiler kapalı
        if hasattr(self, "permissionRequested"):
            from PyQt6.QtWebEngineCore import QWebEnginePermission as P
            self.permissionRequested.connect(lambda i: i.grant() if i.permissionType() in (
                P.PermissionType.MediaAudioCapture, P.PermissionType.ClipboardReadWrite) else i.deny())
        else:
            F, D = QWebEnginePage.Feature, QWebEnginePage.PermissionPolicy
            self.featurePermissionRequested.connect(lambda u, f: self.setFeaturePermission(
                u, f, D.PermissionGrantedByUser if f == F.MediaAudioCapture else D.PermissionDeniedByUser))

    def javaScriptConsoleMessage(self, seviye, metin, satir, kaynak):
        if os.environ.get("ZAMAN_AYIKLA") or seviye.value >= 2:
            print(f"[arayüz:{satir}] {metin}", file=sys.stderr)


class Pencere(QMainWindow):
    def __init__(self, veri):
        super().__init__()
        self.setWindowTitle(BASLIK)
        self.resize(1280, 800)
        self.kopru = Kopru(self)

        self.profil = QWebEngineProfile("zaman", self)
        self.profil.setPersistentStoragePath(str(veri / "kayit"))
        self.profil.setCachePath(str(veri / "onbellek"))
        self.profil.scripts().insert(self.betik())

        self.sayfa = Sayfa(self.profil, self)
        self.sayfa_kur(self.sayfa)
        self.sayfa.fullScreenRequested.connect(self.tam_istek)
        self.kanatlar = Kanatlar(self)
        if OTURUM:
            self.gosterge = ekler.Gosterge(self)
            self.kopru.tusBas.connect(self.gosterge.tus)
            self.gosterge.geldi.connect(lambda v: v and v[0] == "klavye" and self.kopru.yap.emit(
                json.dumps({"is": "duzen", "ad": v[2].split(": ", 1)[1]})))
            self.buyume, self.acik_l = ekler.Buyume(self), []
            self.kopru.acilanlar.connect(self.acilanlar)
            self.kopru.simge.connect(lambda *k: self.buyume.basla(*k, self.acik_l))
            self.sayfa.kanatlar = self.kanatlar
            self.sayfa.settings().setAttribute(QWebEngineSettings.WebAttribute.JavascriptCanOpenWindows, True)
        self.tekler, self.tek_no, self.ikinci = {}, 0, {}
        if OTURUM:
            self.ekr = QTimer(self, singleShot=True, interval=1500)
            self.ekr.timeout.connect(self.ekranlari_kur)
            for s in (QApplication.instance().screenAdded, QApplication.instance().screenRemoved):
                s.connect(lambda _: self.ekr.start())
            self.ekr.start(4000)

        self.gorunum = QWebEngineView(self)
        self.gorunum.setPage(self.sayfa)
        self.gorunum.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self.setCentralWidget(self.gorunum)
        if OTURUM:
            self.setWindowFlag(Qt.WindowType.FramelessWindowHint)
        else:
            QShortcut(QKeySequence("F11"), self, self.tam_degistir)
        self.yukle_t = time.monotonic()
        QTimer.singleShot(0, self.yukle)

        # program kurulup kaldırılınca liste kendiliğinden yenilenir
        self.bekci = QFileSystemWatcher([str(y) for y in programlar.klasorler() if y.is_dir()], self)
        self.say = QTimer(self, singleShot=True, interval=2500)
        self.say.timeout.connect(self.kopru.yeniden_tara)
        self.bekci.directoryChanged.connect(lambda _: self.say.start())
        self.masa_say = QTimer(self, singleShot=True, interval=600)
        self.masa_say.timeout.connect(self.kopru.masa_tara)
        k = masaustu.klasor()
        if k:
            self.masa_bekci = QFileSystemWatcher([str(k)], self)
            self.masa_bekci.directoryChanged.connect(lambda _: self.masa_say.start())

    def sayfa_kur(self, sayfa):
        a, W = sayfa.settings(), QWebEngineSettings.WebAttribute
        a.setAttribute(W.LocalContentCanAccessRemoteUrls, False)
        a.setAttribute(W.JavascriptCanAccessClipboard, True)
        a.setAttribute(W.PlaybackRequiresUserGesture, False)
        a.setAttribute(W.FullScreenSupportEnabled, True)
        a.setAttribute(W.ScrollAnimatorEnabled, False)
        kanal = QWebChannel(sayfa)
        kanal.registerObject("kopru", self.kopru)
        sayfa.setWebChannel(kanal)

    def ekranlari_kur(self):
        """İkinci ve sonraki ekranlara da masaüstü koyar."""
        ana = self.screen()
        var = {e.name(): e for e in QApplication.screens() if e is not ana}
        for ad in [a for a in self.ikinci if a not in var]:
            w = self.ikinci.pop(ad)
            w.bitti = True
            w.close()
        for ad, e in var.items():
            if ad not in self.ikinci:
                w = self.ikinci[ad] = TekPencere(self, 0, "masa2", ad)
                w.setWindowFlag(Qt.WindowType.FramelessWindowHint)
                w.setScreen(e)
                w.setGeometry(e.geometry())
                w.showFullScreen()

    def menu_ac(self, anahtar, o):
        """Sağ tık menüsü: gerçek menü, pencerenin dışına taşabilir."""
        p = o["p"]
        ust = self.tekler.get(int(p[1:])) if p.startswith("t") else self.kanatlar.l.get(int(p[1:])) if p else self
        if not ust:
            return self.kopru.menuSec.emit(anahtar, -1)
        try:
            ink, kagit, _, vurgu = json.loads((sistem.VERI / "tema.json").read_text())
        except (OSError, ValueError):
            ink, kagit, vurgu = "#000000", "#ffffff", "#000080"
        ust_yazi = "#000000" if QColor(vurgu).lightness() > 150 else "#ffffff"
        bicim = f"""QMenu{{background:{kagit};color:{ink};border:2px solid {ink};padding:3px;
            font-family:"Zaman Yazi","DM Mono",monospace;font-size:15px}}
            QMenu::item{{padding:7px 26px 7px 14px;background:transparent}}
            QMenu::item:selected{{background:{vurgu};color:{ust_yazi}}}
            QMenu::item:disabled{{color:#8a8a8a;background:transparent}}
            QMenu::separator{{height:1px;background:{ink};margin:3px 0}}"""
        if getattr(self, "acik_menu", None):
            self.acik_menu.close()
        secim = [-1]

        def kur(m, l):
            m.setStyle(self.menu_stil)
            m.setStyleSheet(bicim)
            for q in l:
                if not q:
                    m.addSeparator()
                    continue
                ad = ("✓ " if q["c"] else "  ") + q["t"] if "c" in q else q["t"]
                ad = ad.replace("&", "&&") + (f"\t{q['k']}" if q.get("k") else "")
                if "alt" in q:
                    kur(m.addMenu(ad), q["alt"])
                    continue
                a = m.addAction(ad)
                a.setEnabled("n" in q)
                a.setData(q.get("n", -1))

        if not hasattr(self, "menu_stil"):
            self.menu_stil = QStyleFactory.create("Fusion")
        m = self.acik_menu = QMenu(ust)
        kur(m, o["l"])
        m.triggered.connect(lambda a: secim.__setitem__(0, a.data()))

        def bitti():
            if self.acik_menu is m:
                self.acik_menu = None
            QTimer.singleShot(0, lambda: (self.kopru.menuSec.emit(anahtar, secim[0]), m.deleteLater()))

        m.aboutToHide.connect(bitti)
        m.popup(ust.gorunum.mapToGlobal(QPoint(o["x"], o["y"])))

    def tek_ac(self, uygulama, yol=""):
        """Kendi oturumumuzda bir uygulamayı ayrı, gerçek pencerede açar."""
        for w in self.tekler.values():
            if uygulama in TEKIL and w.uygulama == uygulama and not getattr(w, "bitti", False) \
                    and (uygulama != "not" or w.yol == yol):
                w.sayfa.runJavaScript(f"window.tekarg?.({json.dumps(yol)})")
                for q in self.kopru.pen.liste() if self.kopru.pen else []:
                    if q["app"] == KIMLIK and q["ad"] == w.windowTitle():
                        self.kopru.pen.yap(q["no"], "ac")
                w.activateWindow()
                return
        self.tek_no += 1
        w = TekPencere(self, self.tek_no, uygulama, yol)
        self.tekler[self.tek_no] = w
        if uygulama == "koru":
            w.setWindowFlag(Qt.WindowType.FramelessWindowHint)
            w.setStyleSheet("background:#000")
            w.showFullScreen()
            return
        w.show()

    def betik(self):
        d = QFile(":/qtwebchannel/qwebchannel.js")
        d.open(QIODevice.OpenModeFlag.ReadOnly)
        kanal_js = bytes(d.readAll()).decode()
        zaman = json.dumps({"surum": SURUM, "sisdil": dil.sistem_dili(), "acilis": ACILIS, "ilk": ilk_acilis(),
                            "ad": platform.node().split(".")[0] or "zaman",
                            "oturum": OTURUM, "bilgi": bilgi(), "prog": self.kopru.liste(),
                            "masa": self.kopru.masa(), "masaYol": str(masaustu.klasor() or Path.home())})
        b = QWebEngineScript()
        b.setName("zaman")
        b.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
        b.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
        b.setSourceCode("if(location.protocol==='file:'){" + kanal_js + "\nwindow.ZAMAN=" + zaman + """;
ZAMAN.bekle=new Promise(t=>new QWebChannel(qt.webChannelTransport,c=>{
  const k=c.objects.kopru;k.degisti.connect(j=>ZAMAN.guncelle?.(JSON.parse(j)));
  k.cevap.connect((n,j)=>{const f=ZAMAN._b.get(n);ZAMAN._b.delete(n);f?.(JSON.parse(j))});
  k.tepsi.connect(j=>ZAMAN.tepsi?.(JSON.parse(j)));k.pano.connect(j=>ZAMAN.pano?.(JSON.parse(j)));
  k.medyaTus.connect(t=>ZAMAN.medya?.(t));k.yap.connect(j=>ZAMAN.yap?.(JSON.parse(j)));
  k.menuSec.connect((a,n)=>ZAMAN.menusec?.(a,n));
  k.ilerleme.connect((y,ad)=>ZAMAN.ilerle?.(y,ad));
  k.masaDegisti.connect(j=>ZAMAN.masaYaz?.(JSON.parse(j)));
  k.pencere.connect(j=>ZAMAN.pencere?.(JSON.parse(j)));
  k.bildirim.connect(j=>ZAMAN.bildirim?.(JSON.parse(j)));t(k)}));
ZAMAN._b=new Map();ZAMAN._n=Math.floor(Math.random()*1e9);  // pencerelerin istekleri karışmasın
ZAMAN.sor=(tur,a)=>ZAMAN.bekle.then(k=>new Promise(t=>{const n=++ZAMAN._n;ZAMAN._b.set(n,t);k.istek(n,tur,JSON.stringify(a??null))}));}""")
        return b

    def tam_degistir(self):
        self.showMaximized() if self.isFullScreen() else self.showFullScreen()

    def tam_istek(self, istek):
        istek.accept()
        if istek.toggleOn():
            self.onceki = self.windowState()
            self.showFullScreen()
        else:
            self.setWindowState(getattr(self, "onceki", Qt.WindowState.WindowMaximized))

    def acilanlar(self, l):
        self.acik_l = l
        self.buyume.liste(l)

    def yukle(self):
        """Sayfa, pencere gerçek boyunu alınca açılır; yoksa kendini küçük ekranda sanıp grupları küçültür."""
        e = self.screen()
        if e and self.gorunum.width() < e.size().width() * .9 and time.monotonic() - self.yukle_t < 2:
            QTimer.singleShot(20, self.yukle)
            return
        self.sayfa.load(QUrl.fromLocalFile(str(SAYFA)))

    def enterEvent(self, olay):
        self.kanatlar.yer_bak()
        # sürüklenen simge buraya bırakılmış olabilir (sayfa yalnız fare kıpırdayınca haber alıyor)
        q = olay.position()
        self.sayfa.runJavaScript(f"window.kanatGir?.(0,{q.x():.0f},{q.y():.0f})")
        super().enterEvent(olay)

    def closeEvent(self, olay):
        if OTURUM and not getattr(self, "bitiyor", False):
            olay.ignore()  # masaüstü Alt+F4 ile kapanmasın
            return
        self.kopru.uc_kapat()
        self.gorunum.setPage(None)
        self.sayfa.deleteLater()
        super().closeEvent(olay)


# ayrı pencerede açılabilen uygulamalar: ad, boy
TEKLER = {"fm": ("Dosya Yöneticisi", 820, 540), "uc": ("Uçbirim", 780, 480),
          "gor": ("Resim Gösterici", 860, 620), "cali": ("Çalıştır", 440, 340),
          "pano": ("Pano", 420, 420), "alarmc": ("Alarm", 380, 210),
          "yazp": ("Yazı", 840, 660), "ciz": ("Çizim", 940, 640), "kart": ("Kartoteks", 520, 520),
          "skay": ("Ses Kaydedici", 480, 340), "kar": ("Karakter Tablosu", 520, 480),
          "bul": ("Ara", 760, 560), "ekl": ("Ekran Klavyesi", 860, 330)}
# masaüstünün kendi programları; ayrı pencerede oldukları için yeni açılan hep öne gelir
AYRI = {"not": ("Notlar", 480, 400), "hesap": ("Hesap makinesi", 300, 420), "saat": ("Saat", 410, 390),
        "takvim": ("Takvim", 400, 550), "muzik": ("Müzik Çalar", 450, 480), "video": ("Video Oynatıcı", 640, 600),
        "piyano": ("Piyano", 480, 210), "mayin": ("Mayın tarlası", 344, 424), "yilan": ("Yılan", 350, 420),
        "sol": ("Solitaire", 610, 510), "rad": ("İnternet Radyosu", 470, 450), "sesd": ("Ses Ayarı", 430, 550),
        "durum": ("Durum", 450, 470), "gnc": ("Güncellemeler", 520, 480), "dsk": ("Disk Yöneticisi", 580, 460),
        "yzc": ("Yazıcılar", 570, 410), "klv": ("Klavye", 440, 510), "klt": ("Kilit ve uyku", 440, 390),
        "vrs": ("Varsayılan programlar", 430, 470), "trh": ("Tarih ve saat", 430, 410),
        "dil": ("Dil", 470, 560), "frh": ("Fare hızı ve pencereler", 450, 560), "agx": ("Ağ ve VPN", 470, 510),
        "eris": ("Erişilebilirlik", 430, 420), "hsp": ("Kullanıcı hesapları", 480, 400), "ekk": ("Ekran Görüntüsü", 430, 420),
        "mak": ("Makro Kaydedici", 480, 510), "bilgi": ("Hakkında", 350, 260)}
TEKLER |= AYRI | {"koru": ("Ekran Koruyucu", 800, 600)}
TEKIL = ("yazp", "ciz", "kart", "skay", "kar", "bul", "ekl", "koru", *AYRI)  # bir kez açılır, yine istenince öne gelir


class Kanat(QMainWindow):
    """Masaüstü sayfasının açtığı pencere: içini sayfa çizer, çerçevesini pencere yöneticisi."""

    def __init__(self, k):
        super().__init__()
        self.k, self.no, self.bitti = k, 0, False
        self.sayfa = Sayfa(k.ana.profil, self)
        self.sayfa.kanat = True
        self.sayfa.settings().setAttribute(QWebEngineSettings.WebAttribute.JavascriptCanAccessClipboard, True)
        self.gorunum = QWebEngineView(self)
        self.gorunum.setPage(self.sayfa)
        self.gorunum.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self.setCentralWidget(self.gorunum)
        self.gorunum.setFocus()
        self.isaret = None

    def changeEvent(self, olay):
        if olay.type() == QEvent.Type.ActivationChange:
            self.k.yer_bak()
        super().changeEvent(olay)

    def enterEvent(self, olay):
        self.k.yer_bak()
        # sürüklenen simge buraya bırakılmış olabilir (sayfa yalnız fare kıpırdayınca haber alıyor)
        q = olay.position()
        self.k.ana.sayfa.runJavaScript(f"window.kanatGir?.({self.no},{q.x():.0f},{q.y():.0f})")
        super().enterEvent(olay)

    def closeEvent(self, olay):
        if self.bitti:
            self.gorunum.setPage(None)
            self.sayfa.deleteLater()
            self.deleteLater()
            return
        olay.ignore()  # kapatmayı sayfa yapar: grup simgeye iner, soru kutusu "vazgeç" sayılır
        self.k.ana.sayfa.runJavaScript(f"window.kanatKapat?.({self.no})")


class Kanatlar:
    """Kanat pencerelerin defteri. Yerleri labwc'nin pencere kuralıyla verilir (Wayland'da
    program kendi yerini seçemez); toplu açılışta kural bir kez yazılır."""

    def __init__(self, ana):
        self.ana, self.l, self.bekle, self.sira, self.istek = ana, {}, [], [], []
        self.say = QTimer(ana, singleShot=True, interval=60)
        self.say.timeout.connect(self.goster)
        # elle taşınan grubun yeri: taşıma bitince (fare bir pencereye girince ya da öndeki değişince) bakılır
        self.bulucu = ekler.Bulucu(ana)
        self.bulucu.bulundu.connect(self.bulundu)
        self.bak = QTimer(ana, singleShot=True, interval=700)
        self.bak.timeout.connect(self.ara)

    def yer_bak(self):
        self.bak.start()

    def ara(self):
        ekran = self.ana.screen()
        l = [w for w in self.l.values() if w.isaret and w.isVisible() and not w.isMaximized()]
        if ekran and l:
            for w in l:
                w.isaret.update()  # renk teması değişmişse işaret de yenilensin
            adlar = [w.ad for w in l]
            QTimer.singleShot(80, lambda: self.bulucu.ara(adlar, ekran.name()))

    def bulundu(self, s):
        o = self.ana.screen().devicePixelRatio()
        no = {w.ad: w.no for w in self.l.values() if w.isaret}
        # sayfa pencereyi çerçevesiyle sayar: içerik 2 sağda, 30 aşağıda başlar
        q = {no[a]: [round(x / o) - 2, round(y / o) - 30] for a, (x, y) in s.items() if a in no}
        if q:
            self.ana.sayfa.runJavaScript(f"window.kanatYer?.({json.dumps(q)})")

    def yeni(self):
        w = Kanat(self)
        self.bekle.append(w)
        QTimer.singleShot(0, self.esle)
        return w.sayfa

    def esle(self):
        """Pencere ile sayfanın isteği hangi sırayla gelirse gelsin birbirini bulur."""
        while self.bekle and self.istek:
            self.ac(self.bekle.pop(0), self.istek.pop(0))

    def ac(self, w, o):
        w.no, w.ad = o["no"], o["t"]
        self.l[w.no] = w
        if o.get("kutu"):
            w.ad = w.ad.rstrip("\u2060") + "\u2061"
        w.setWindowTitle(w.ad)
        if o.get("grup") and OTURUM:
            w.isaret = ekler.Isaret(w, w.ad)
        w.sayfa.titleChanged.connect(lambda t, w=w: self.baslik(w, t))
        w.resize(max(120, o["en"]), max(60, o["boy"]))
        self.sira.append((w, (o["x"], o["y"]) if "x" in o else None))
        self.say.start()
        if o.get("kapa"):
            self.yap({"is": "kapa", "no": w.no})

    def yap(self, o):
        i = o["is"]
        if i == "ac":
            self.istek.append(o)
            self.esle()
        elif i == "duz":
            for q in o["l"]:
                w = self.l.get(q["no"])
                if not w:
                    continue
                if "x" in q:
                    w.hide()  # yer kuralı yalnız pencere yeniden açılınca işler
                    self.sira.append((w, (q["x"], q["y"])))
                w.resize(max(120, q["en"]), max(60, q["boy"]))
            if self.sira:
                self.say.start()
        elif i == "kapa":
            for q in self.istek:  # daha açılmadan kapatıldıysa
                if q["no"] == o["no"]:
                    q["kapa"] = True
            w = self.l.pop(o["no"], None)
            self.sira = [q for q in self.sira if q[0] is not w]
            if w:
                w.bitti = True
                w.close()
        elif i == "buyut" and o["no"] in self.l:
            w = self.l[o["no"]]
            w.showNormal() if w.isMaximized() else w.showMaximized()
        elif i in ("gizle", "goster"):
            for w in self.l.values():
                w.setVisible(i == "goster")

    def baslik(self, w, t):
        if t and not w.ad.endswith("\u2061"):
            w.ad = t
            w.setWindowTitle(t)
            if w.isaret:
                w.isaret.ad = t
                w.isaret.update()

    def goster(self):
        l, self.sira = self.sira, []
        y = {w.ad: yer for w, yer in l if yer}
        if y and any(sistem.YERLER.get(a) != b for a, b in y.items()):
            sistem.YERLER.update(y)
            sistem.labwc_yaz()
            sistem.calistir("labwc", "--reconfigure")
            QTimer.singleShot(120, lambda: [w.show() for w, _ in l if w.no in self.l])
        else:
            for w, _ in l:
                w.show()


class TekPencere(QMainWindow):
    """Tek uygulamalık pencere (Dosya Yöneticisi gibi). Çerçevesini pencere yöneticisi çizer."""

    def __init__(self, ana, no, uygulama, yol):
        super().__init__()
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.ana, self.no, self.uygulama, self.yol = ana, no, uygulama, yol
        ad, en, boy = TEKLER.get(uygulama) or (f"Zamanda Yolculuk, ekran {yol}", 800, 600)
        if uygulama in TEKLER:
            ad = dil.t(ad)
        self.setWindowTitle(ad)
        self.resize(en, boy)
        self.sayfa = Sayfa(ana.profil, self)
        ana.sayfa_kur(self.sayfa)
        self.sayfa.titleChanged.connect(self.baslik)
        self.gorunum = QWebEngineView(self)
        self.gorunum.setPage(self.sayfa)
        self.gorunum.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self.setCentralWidget(self.gorunum)
        self.gorunum.setFocus()
        u, q = QUrl.fromLocalFile(str(SAYFA)), QUrlQuery()
        for k, v in (("tek", uygulama), ("no", str(no)), ("yol", yol)):
            q.addQueryItem(k, QUrl.toPercentEncoding(v).data().decode())
        u.setQuery(q)
        self.sayfa.load(u)

    def baslik(self, t):
        if self.uygulama != "masa2" and t and not t.startswith(BASLIK) and "index.html" not in t:
            self.setWindowTitle(t[:200])

    def closeEvent(self, olay):
        if self.uygulama == "masa2" and not getattr(self, "bitti", False):
            olay.ignore()  # masaüstü Alt+F4 ile kapanmasın
            return
        if self.uygulama in TEKIL and not getattr(self, "bitti", False):  # son yazılanlar kaydolsun
            olay.ignore()
            self.bitti = True
            self.hide()
            self.sayfa.runJavaScript("window.kapanis?.()")
            QTimer.singleShot(700, self.close)
            return
        self.ana.tekler.pop(self.no, None)
        self.ana.kopru.uc_kapat(self.no)
        self.ana.kopru.calar.pop(self.uygulama, None)
        self.gorunum.setPage(None)
        self.sayfa.deleteLater()
        super().closeEvent(olay)


def main():
    if not SAYFA.exists():
        print("Arayüz dosyası yok:", SAYFA)
        return 1
    QApplication.setDesktopFileName(KIMLIK)
    app = QApplication(sys.argv)
    app.setApplicationName(KIMLIK)
    # setApplicationDisplayName kullanma: pencere adına ek koyar, labwc kuralı masaüstünü tanımaz
    app.setWindowIcon(QIcon(str(BURASI / "simge.png")))
    if not QIcon.themeName() or QIcon.themeName() == "hicolor":
        QIcon.setThemeName("breeze")
    QIcon.setFallbackThemeName("hicolor")

    veri = Path(QStandardPaths.writableLocation(
        QStandardPaths.StandardLocation.GenericDataLocation)) / KIMLIK
    veri.mkdir(parents=True, exist_ok=True)
    kilit = QLockFile(str(veri / "kilit"))
    if not kilit.tryLock(200):
        QMessageBox.information(None, dil.t("Zamanda Yolculuk"), dil.t("Zamanda Yolculuk zaten açık."))
        return 0
    if OTURUM:
        sistem.ekran_yukle()
        sistem.bekleme()
        QApplication.setDoubleClickInterval(yeni.cift_sure(yeni.fare()))
        # güç düğmesine basınca bilgisayar sormadan kapanmasın; biz kapanınca engel de kalkar
        sistem.tekil("gucdugme", "systemd-inhibit", "--what=handle-power-key", "--who=Zamanda Yolculuk",
                     "--why=Güç düğmesi Bilgisayarı Kapat penceresini açar", "--mode=block",
                     "tail", f"--pid={os.getpid()}", "-f", "/dev/null")
    p = Pencere(veri)
    p.showMaximized()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
