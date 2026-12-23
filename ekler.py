# Lisans: GPL-3.0 (LICENSE dosyasına bak)
"""Açılış listesi, tuş göstergesi ve grup pencerelerinin yerini bulma."""
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

from PyQt6.QtCore import QObject, QPoint, QRect, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QImage, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import QWidget

import dil
import katman
import programlar
import sistem

BURASI = Path(__file__).resolve().parent
BIZ = {"labwc", "wlroots"}


# ------------------------------------------------------------------ açılışta başlayan programlar
def _liste(s):
    return {x for x in s.split(";") if x}


def acilis(_=None):
    """Öteki masaüstlerinin de kullandığı açılış klasörü (~/.config/autostart). Yalnız okur."""
    d = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "autostart"
    dil = (os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or "tr").split(".")[0]
    l = []
    for y in sorted(d.glob("*.desktop")) if d.is_dir() else []:
        b = programlar.oku(y)
        if not b or not b.get("Exec") or not b.get("Name") or b.get("Type", "Application") != "Application":
            continue
        if programlar.evet(b, "Hidden") or b.get("X-GNOME-Autostart-enabled", "").lower() == "false":
            continue
        if Path("/etc/xdg/autostart", y.name).exists():
            continue  # sistem hizmetinin kişisel ayarı; o masaüstünün kendi işi
        yalniz, degil = _liste(b.get("OnlyShowIn", "")), _liste(b.get("NotShowIn", ""))
        if yalniz and not yalniz & BIZ or degil & BIZ or "zamanda-yolculuk" in b["Exec"]:
            continue
        if b.get("TryExec") and not shutil.which(b["TryExec"]):
            continue
        l.append({"id": y.stem, "ad": programlar.yerel(b, "Name", dil), "ikon": b.get("Icon", ""), "yol": str(y)})
    return l


# ------------------------------------------------------------------ ses ve parlaklık göstergesi
def tus(is_):
    """Klavye tuşunun işini yapar. Döner: (simge, yüzde ya da None, yazı)"""
    if is_ == "duzen":
        d = sistem.duzen_degis()["ad"]
        return ("klavye", None, f"Klavye: {d}") if d else None
    if is_ in ("ses+", "ses-"):
        if is_ == "ses+":
            sistem.calistir("wpctl", "set-mute", sistem.CIKIS, "0")
            s = sistem.ses_oku()
            if not s or s["hacim"] < 100:  # %100'ün üstüne tuşla çıkılmaz, Ses Ayarı'ndan çıkılır
                sistem.calistir("wpctl", "set-volume", "-l", "1.0", sistem.CIKIS, "5%+")
        else:
            sistem.calistir("wpctl", "set-volume", sistem.CIKIS, "5%-")
    elif is_ == "sessiz":
        sistem.calistir("wpctl", "set-mute", sistem.CIKIS, "toggle")
    elif is_ == "mik":
        sistem.calistir("wpctl", "set-mute", "@DEFAULT_AUDIO_SOURCE@", "toggle")
        k, c, _ = sistem.calistir("wpctl", "get-volume", "@DEFAULT_AUDIO_SOURCE@")
        return None if k else ("mik", None, "Mikrofon kapalı" if "MUTED" in c else "Mikrofon açık")
    elif is_ in ("isik+", "isik-"):
        p = sistem.parlaklik_oku()
        if p is None:
            return None
        p = max(5, min(100, p + (10 if is_ == "isik+" else -10)))
        sistem.parlaklik(p)
        return "ekran", p, f"Parlaklık %{p}"
    else:
        return None
    s = sistem.ses_oku()
    if not s:
        return None
    return "ses", 0 if s["sessiz"] else s["hacim"], "Ses kapalı" if s["sessiz"] else f"Ses %{s['hacim']}"


def renkler():
    try:
        t = json.loads((sistem.VERI / "tema.json").read_text())
        if len(t) == 4:
            return t
    except (OSError, ValueError):
        pass
    return ["#000000", "#ffffff", "#c0c0c0", "#000080"]


class Gosterge(QWidget):
    """Küçük pano: simge, dolan kutucuklar, yüzde. Ekranın en üst katmanına konur (katman.py);
    masaüstü bunu desteklemiyorsa ipucu türünde bir pencere olarak gösterilir."""
    geldi = pyqtSignal(object)
    EN, BOY = 336, 84

    def __init__(self, ana):
        super().__init__(ana, Qt.WindowType.ToolTip | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.ana, self.v = ana, ("ses", 0, "")
        self.setFixedSize(self.EN, self.BOY)
        self.say = QTimer(self, singleShot=True, interval=1500)
        self.say.timeout.connect(self.kapa)
        self.kat = None
        self.geldi.connect(self.goster)
        self.kilit = threading.Lock()

    def tus(self, is_):
        def yap():
            with self.kilit:  # tuş basılı tutulunca işler sırayla
                try:
                    v = tus(is_)
                except Exception as h:  # gösterge çıkmıyorsa nedeni oturum.log'da görünsün
                    v = None
                    print(f"[tuş] {is_}: {h!r}", file=sys.stderr, flush=True)
                print(f"[tuş] {time.strftime('%H:%M:%S')} {is_} -> {v}", file=sys.stderr, flush=True)
                self.geldi.emit(v)
        threading.Thread(target=yap, daemon=True).start()

    def goster(self, v):
        if not v:
            return
        self.v = v
        if not self.katmana():
            if not self.isVisible():
                a = self.ana
                self.move(a.mapToGlobal(QPoint((a.width() - self.EN) // 2, a.height() - self.BOY - 150)))
                self.show()
            self.update()
        self.say.start()

    def katmana(self):
        e = self.ana.screen()
        o = max(1, math.ceil(e.devicePixelRatio())) if e else 1
        r = QImage(self.EN * o, self.BOY * o, QImage.Format.Format_RGB32)
        r.setDevicePixelRatio(o)
        p = QPainter(r)
        self.boya(p)
        p.end()
        veri = r.constBits().asstring(r.sizeInBytes())
        for _ in range(2):  # açık bağlantı kopmuşsa bir kez yenisi kurulur
            eski = self.kat
            try:
                if not self.kat:
                    self.kat = katman.Katman(self.EN, self.BOY, 150, o)
                cizildi = self.kat.ciz(veri)
                print("[gösterge] ekranda" if cizildi else "[gösterge] yollandı, ekrandan yanıt yok",
                      file=sys.stderr, flush=True)
                return True
            except (OSError, ValueError) as h:
                if self.kat:
                    self.kat.kapat()
                self.kat = None
                if not eski:
                    print(f"[gösterge] katman: {h}", file=sys.stderr, flush=True)
                    return False
        return False

    def kapa(self):
        if self.kat:
            self.kat.kapat()
            self.kat = None
        self.hide()

    def paintEvent(self, _):
        self.boya(QPainter(self))

    def boya(self, p):
        simge, y, yazi = self.v
        yazi = dil.t(yazi)
        ink, _k, _z, vurgu = renkler()
        p.fillRect(self.rect(), QColor("#c0c0c0"))
        p.setPen(QPen(QColor(ink), 2))
        p.drawRect(1, 1, self.EN - 2, self.BOY - 2)
        p.fillRect(2, 2, self.EN - 4, 2, QColor("#ffffff"))
        p.fillRect(2, 2, 2, self.BOY - 4, QColor("#ffffff"))
        p.fillRect(2, self.BOY - 4, self.EN - 4, 2, QColor("#808080"))
        p.fillRect(self.EN - 4, 2, 2, self.BOY - 4, QColor("#808080"))
        r = QPixmap(str(BURASI / f"oturum/paylas/g-{simge}.png"))
        p.drawPixmap(QRect(18, 18, 48, 48), r)
        f = QFont("Zaman Yazi")
        f.setStyleHint(QFont.StyleHint.Monospace)
        f.setPixelSize(16)
        p.setFont(f)
        p.setPen(QColor("#000000"))
        if y is None:
            p.drawText(QRect(82, 0, self.EN - 96, self.BOY), Qt.AlignmentFlag.AlignVCenter, yazi)
            return
        p.drawText(QRect(82, 12, self.EN - 96, 26), Qt.AlignmentFlag.AlignVCenter, yazi)
        p.fillRect(82, 44, 236, 22, QColor("#000000"))
        p.fillRect(84, 46, 232, 18, QColor("#ffffff"))
        for i in range(min(20, round(y / 5))):
            p.fillRect(86 + i * 11 + i // 2, 48, 9, 14, QColor(vurgu))


# ------------------------------------------------------------------ grup pencerelerinin yeri
# Wayland'da program kendi penceresinin yerini öğrenemez. Pencerenin sol üst köşesine, renkten yalnız
# bir ton oynayan (gözle seçilmeyen) 24 piksellik bir işaret konur; ekranın bellekteki görüntüsünde
# aranınca yeri bulunur. Görüntü hiçbir yere yazılmaz.
ISARET = 24


def isaret(ad):
    ham = int.from_bytes(hashlib.sha256(ad.encode()).digest()[:9], "big")
    r = QColor(renkler()[1])
    t = (r.red(), r.green(), r.blue())
    return bytes(t[i % 3] ^ (ham >> i & 1) for i in range(ISARET * 3))


class Isaret(QWidget):
    def __init__(self, ust, ad):
        super().__init__(ust)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setGeometry(0, 0, ISARET, 1)
        self.ad = ad
        self.raise_()
        self.show()

    def paintEvent(self, _):
        b = isaret(self.ad)
        r = QImage(ISARET, 1, QImage.Format.Format_RGB32)
        for i in range(ISARET):
            r.setPixelColor(i, 0, QColor(b[i * 3], b[i * 3 + 1], b[i * 3 + 2]))
        QPainter(self).drawImage(0, 0, r)


class Bulucu(QObject):
    """İşaretleri ekranda arar; sonucu {ad: (x, y)} olarak yollar."""
    bulundu = pyqtSignal(object)

    def __init__(self, ust):
        super().__init__(ust)
        self.suruyor = False

    def ara(self, adlar, ekran):
        if self.suruyor or not adlar or not shutil.which("grim"):
            return
        self.suruyor = True
        d = {a: isaret(a) for a in adlar}

        def yap():
            s = {}
            try:
                h = subprocess.run(["grim", "-t", "ppm", "-o", ekran, "-"], env=sistem.ORTAM, capture_output=True,
                                   timeout=6).stdout
                m = re.match(rb"P6\s+(\d+)\s+(\d+)\s+255\s", h)
                en = int(m[1]) if m else 0
                for a, b in d.items():
                    i = h.find(b, m.end()) if m else -1
                    while i >= 0 and (i - m.end()) % 3:
                        i = h.find(b, i + 1)
                    if i >= 0:
                        n = (i - m.end()) // 3
                        s[a] = (n % en, n // en)
            except (OSError, subprocess.SubprocessError):
                pass
            self.suruyor = False
            self.bulundu.emit(s)
        threading.Thread(target=yap, daemon=True).start()


# ------------------------------------------------------------------ açılan pencere simgeden büyür
class Buyume(QWidget):
    """Simgeden yeni pencereye doğru büyüyen sarı çerçeveler. Tıklamayı ve klavyeyi tutmaz.
    Yeni pencerenin yeri, açılmadan önceki ve sonraki ekran görüntüsü karşılaştırılarak bulunur;
    görüntüler küçültülüp yalnız bellekte tutulur."""
    KUCUK, ADIM = 8, 9
    cekildi = pyqtSignal(int, object)

    def __init__(self, ana):
        super().__init__(ana, Qt.WindowType.ToolTip | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.ana, self.no, self.bas, self.once, self.nolar = ana, 0, None, None, None
        self.son, self.adim = None, 0
        self.say = QTimer(self, interval=32)
        self.say.timeout.connect(self.ilerle)
        self.sure = QTimer(self, singleShot=True, interval=9000)
        self.sure.timeout.connect(self.vazgec)
        self.cekildi.connect(self.geldi)

    def vazgec(self):
        self.bas = self.once = self.nolar = None

    def cek(self, no):
        e = self.ana.screen()
        if not e or not shutil.which("grim"):
            return
        ad = e.name()

        def yap():
            try:
                h = subprocess.run(["grim", "-t", "ppm", "-o", ad, "-"], env=sistem.ORTAM, capture_output=True,
                                   timeout=6).stdout
                r = QImage.fromData(h, "PPM")
                if r.isNull():
                    return
                k = r.scaled(r.width() // self.KUCUK, r.height() // self.KUCUK).convertToFormat(QImage.Format.Format_Grayscale8)
                s, n = k.constBits().asstring(k.sizeInBytes()), k.bytesPerLine()
                self.cekildi.emit(no, (k.width(), k.height(), b"".join(s[i * n:i * n + k.width()] for i in range(k.height()))))
            except (OSError, subprocess.SubprocessError, RuntimeError):
                pass
        threading.Thread(target=yap, daemon=True).start()

    def basla(self, x, y, en, boy, pencereler):
        """Simgeye basıldı: yerini ve o anki ekranı aklında tut."""
        self.no += 1
        self.bas, self.once, self.nolar = QRect(x, y, en, boy), None, {q["no"] for q in pencereler}
        self.sure.start()
        self.cek(self.no)

    def liste(self, l):
        if self.nolar is not None and any(q["no"] not in self.nolar and not q["kucuk"] for q in l):
            self.nolar = None
            no = self.no
            QTimer.singleShot(50, lambda: self.cek(no))

    def geldi(self, no, r):
        if no != self.no or not self.bas:
            return
        if not self.once:
            self.once = r
            return
        a = fark(self.once, r)
        bas = self.bas
        self.vazgec()
        if a:
            o = self.KUCUK / self.ana.screen().devicePixelRatio()
            self.git(bas, QRect(*(round(v * o) for v in a)))

    def git(self, bas, son):
        self.kaynak, self.son, self.adim = bas, son, 0
        self.setGeometry(QRect(self.ana.mapToGlobal(QPoint(0, 0)), self.ana.size()))
        self.show()
        self.say.start()

    def ilerle(self):
        self.adim += 1
        if self.adim > self.ADIM + 3:
            self.say.stop()
            self.hide()
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        p.fillRect(self.rect(), QColor(0, 0, 0, 0))
        if not self.son:
            return
        for i in range(4):  # öndeki çerçeve ve izi
            a = self.adim - i
            if not 0 <= a <= self.ADIM:
                continue
            t = a / self.ADIM
            b, s = self.kaynak, self.son
            x, y, e, v = (round(q + (w - q) * t) for q, w in zip(b.getRect(), s.getRect()))
            for kal, renk in ((5, "#000000"), (3, "#ffe600")):
                p.setPen(QPen(QColor(renk), kal, Qt.PenStyle.SolidLine, Qt.PenCapStyle.SquareCap, Qt.PenJoinStyle.MiterJoin))
                p.drawRect(x + 2, y + 2, max(1, e - 5), max(1, v - 5))


def fark(a, b):
    """İki küçük görüntüde değişen en büyük bitişik bölge: (x, y, en, boy) ya da None."""
    if a[:2] != b[:2]:
        return None
    en, boy = a[:2]
    d = bytearray(1 if abs(x - y) > 10 else 0 for x, y in zip(a[2], b[2]))
    iyi, cok = None, max(60, en * boy // 150)
    for i in range(en * boy):
        if d[i] != 1:
            continue
        d[i], yig, n = 2, [i], 0
        x0 = x1 = i % en
        y0 = y1 = i // en
        while yig:
            j = yig.pop()
            n += 1
            x, y = j % en, j // en
            x0, x1, y0, y1 = min(x0, x), max(x1, x), min(y0, y), max(y1, y)
            for u, v in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1), (x - 2, y), (x + 2, y), (x, y - 2), (x, y + 2)):
                if 0 <= u < en and 0 <= v < boy and d[v * en + u] == 1:
                    d[v * en + u] = 2
                    yig.append(v * en + u)
        if n > cok:
            iyi, cok = (x0, y0, x1 - x0 + 1, y1 - y0 + 1), n
    return iyi


def steam_resmi(no):
    """Steam'in kendi klasöründeki oyun simgesi. Yalnız okur."""
    ev, l = Path.home(), []
    for k in (ev / ".local/share/Steam", ev / ".steam/steam",
              ev / ".var/app/com.valvesoftware.Steam/.local/share/Steam"):
        d = k / "appcache/librarycache"
        l += [d / f"{no}_icon.jpg"]
        if (d / no).is_dir():  # yeni düzen: 40 harfli ad simgedir, ötekiler kapak
            l += sorted(y for y in (d / no).glob("*.jpg") if re.fullmatch(r"[0-9a-f]{40}", y.stem))
    return [str(y) for y in l if y.is_file()]
