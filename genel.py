# Lisans: GPL-3.0 (LICENSE dosyasına bak)
"""Zorla kapatma, resim önizlemesi, ağ sürücüleri, kullanıcı hesapları ve sürüm paketi."""
import base64
import json
import os
import re
import shutil
import signal
import subprocess
import tempfile
import time
import zipfile
from pathlib import Path
from urllib.parse import quote, unquote

from PyQt6.QtCore import QBuffer, QByteArray, QIODevice, Qt
from PyQt6.QtGui import QImage, QImageReader

import dosyalar
from dosyalar import Hata, dene, yol_al
from sistem import BURASI, ORTAM, VERI, calistir, eksik

# ------------------------------------------------------------------ zorla kapatma
DOKUNMA = {"labwc", "Xwayland", "systemd", "dbus-broker", "dbus-daemon", "dbus-broker-lau", "sddm-helper",
           "pipewire", "wireplumber", "swaybg", "swayidle", "gtklock", "swaylock", "init"}


def surecler():
    """{pid: (üst pid, ad, komut parçaları)}; yalnız bu kullanıcının süreçleri."""
    d, ben = {}, os.getuid()
    for y in Path("/proc").iterdir():
        if not y.name.isdigit():
            continue
        try:
            if y.stat().st_uid != ben:
                continue
            s = (y / "stat").read_text(errors="replace")
            kom = (y / "cmdline").read_bytes().decode(errors="replace").split("\0")
            d[int(y.name)] = (int(s.rsplit(")", 1)[1].split()[1]), s[s.index("(") + 1:s.rindex(")")],
                              [q for q in kom if q])
        except (OSError, ValueError, IndexError):
            pass
    return d


def surec_bul(app, d):
    """Pencere adından (app_id) programın süreçleri. Emin olunamayan hiçbir şey eklenmez."""
    app = str(app or "")
    a, bul = app.lower(), set()
    if not a or a.startswith("zamanda-yolculuk"):
        return set()
    m = re.fullmatch(r"steam_app_(\d+)", a)
    taban = lambda q: re.split(r"[\\/]", q)[-1].lower()
    for p, (_, ad, kom) in d.items():
        if m:
            if m[1] != "0" and "SteamLaunch" in kom and f"AppId={m[1]}" in kom:
                bul.add(p)
        elif a.endswith(".exe"):
            if any(taban(q) == a for q in kom[:3]):
                bul.add(p)
        elif kom and (taban(kom[0]) in (a, a.split(".")[-1]) or ad.lower() == a[:15]):
            bul.add(p)
    # başlattıkları da onunla gider
    ek = True
    while ek:
        ek = {p for p, (u, _, _) in d.items() if u in bul and p not in bul}
        bul |= ek
    # kendimiz, bizi başlatanlar ve oturumun temeli hiç kapatılmaz
    koru, p = {1}, os.getpid()
    while p and p not in koru:
        koru.add(p)
        p = d.get(p, (0,))[0]
    return {p for p in bul if p not in koru and d[p][1] not in DOKUNMA
            and not any(q.endswith(("zaman.py", "masaustu.sh")) for q in d[p][2])}


def oldur(app, birimler=()):
    """Programı hemen sonlandırır. Döner: hata yazısı ya da boş."""
    d = surecler()
    l = surec_bul(app, d)
    for b in birimler:
        k, c, _ = calistir("systemctl", "--user", "show", "-p", "ControlGroup", "--value", "--", b)
        try:
            l |= {int(x) for x in Path("/sys/fs/cgroup" + c.strip(), "cgroup.procs").read_text().split()} \
                if c.strip().endswith((".scope", ".service")) else set()
        except (OSError, ValueError):
            pass
    l -= {os.getpid()}
    if not l:
        return "Bu pencerenin hangi programa ait olduğu bulunamadı, bu yüzden bir şey kapatılmadı."
    for s in (signal.SIGTERM, signal.SIGKILL):
        for p in l:
            try:
                os.kill(p, s)
            except OSError:
                pass
        for _ in range(12):
            time.sleep(.1)
            if not any(Path(f"/proc/{p}").exists() and not olu(p) for p in l):
                return ""
    return "Program kapanmadı. Bilgisayarı yeniden başlatman gerekebilir."


def olu(p):
    try:
        return Path(f"/proc/{p}/stat").read_text().rsplit(")", 1)[1].split()[0] in ("Z", "X")
    except (OSError, IndexError):
        return True


# ------------------------------------------------------------------ resim önizlemesi
FILM = {".mp4", ".webm", ".mkv", ".ogv", ".mov", ".m4v", ".avi"}
RESIM = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".svg", ".ico", ".tif", ".tiff"}


def _png(r):
    v = QByteArray()
    b = QBuffer(v)
    b.open(QIODevice.OpenModeFlag.WriteOnly)
    r.save(b, "PNG")
    return "data:image/png;base64," + base64.b64encode(v.data()).decode()


@dene
def onizle(a):
    """Bir resmin ya da videonun en çok 96 noktalık küçük hâli; olmazsa boş."""
    y = yol_al(a)
    u = y.suffix.lower()
    if u not in RESIM | FILM or not y.is_file():
        return {"src": ""}
    if u in FILM:
        if not shutil.which("ffmpeg"):
            return {"src": ""}
        try:
            c = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-ss", "1", "-i", str(y), "-frames:v", "1", "-vf",
                                "scale=96:96:force_original_aspect_ratio=decrease", "-f", "image2pipe", "-c:v",
                                "png", "-"], capture_output=True, timeout=10, env=ORTAM).stdout
        except (OSError, subprocess.SubprocessError):
            return {"src": ""}
        r = QImage.fromData(c)
    else:
        if y.stat().st_size > 60_000_000:
            return {"src": ""}
        o = QImageReader(str(y))
        o.setAutoTransform(True)
        b = o.size()
        if not b.isValid() or b.width() * b.height() > 120_000_000:
            return {"src": ""}
        if b.width() > 96 or b.height() > 96 or u == ".svg":
            o.setScaledSize(b.scaled(96, 96, Qt.AspectRatioMode.KeepAspectRatio))
        r = o.read()
    return {"src": "" if r.isNull() else _png(r)}


# ------------------------------------------------------------------ ağ sürücüleri
AGTUR = ("smb", "sftp", "ftp", "ftps", "dav", "davs")


def adres(s):
    r"""\\bilgisayar\klasör, //bilgisayar/klasör ya da smb://… -> (tür, bilgisayar, yol)"""
    s = str(s).strip()
    if s.startswith("\\\\"):
        s = "smb:" + s.replace("\\", "/")
    elif s.startswith("//"):
        s = "smb:" + s
    elif "://" not in s:
        s = "smb://" + s.replace("\\", "/")
    m = re.fullmatch(r"([a-z]+)://(?:[^@/\s]*@)?([A-Za-z0-9._-]+|\[[0-9a-fA-F:]+\])(:\d{1,5})?(/[^\0\n]*)?", s)
    if not m or m[1] not in AGTUR:
        raise Hata("Adres anlaşılmadı. Örnek: \\\\bilgisayar\\klasör")
    return m[1], m[2] + (m[3] or ""), (m[4] or "/").strip("/")


def ag_yolu(u):
    """Bağlı ağ sürücüsünün klasörü (gvfs)."""
    m = re.match(r"([a-z]+)://(?:([^@/]*)@)?([^/]+)/?([^/]*)", u)
    if not m:
        return ""
    tur, kul, sun, pay = m[1], unquote(m[2] or "").split(";")[-1].lower(), m[3].split(":")[0].lower(), \
        unquote(m[4]).lower()
    try:
        for y in dosyalar.gvfs().iterdir():
            t, _, k = y.name.partition(":")
            d = dict(q.split("=", 1) for q in unquote(k).lower().split(",") if "=" in q)
            if (t.startswith("smb-share") if tur == "smb" else t in (tur, "dav" if tur == "davs" else tur)) \
                    and sun in (d.get("server"), d.get("host")) and (tur != "smb" or d.get("share") == pay) \
                    and (not kul or d.get("user", kul) == kul):
                return str(y)
    except OSError:
        pass
    return ""


def ag_suruculer():
    k, c, _ = calistir("gio", "mount", "-l", sure=6)
    l = {}
    for ad, u in re.findall(r"Mount\(\d+\): (.+?) -> (\S+)", c if not k else ""):
        if u.split("://")[0] in AGTUR and not re.fullmatch(r"smb://[^/]+/?", u):
            l[u] = {"ad": re.sub(r" (on|üzerinde) .*$", "", ad) if " on " in ad else ad, "yol": ag_yolu(u),
                    "tur": "ag", "aygit": u}
    return [q for q in l.values() if q["yol"]]


def _bagla(u, sifre):
    """(kod, çıktı+hata). Parola komut satırına yazılmaz, gio'ya içeriden verilir."""
    if sifre is None:
        k, c, h = calistir("gio", "mount", "-a", u, sure=30)
    else:
        k, c, h = calistir("gio", "mount", u, sure=30, girdi=sifre + "\n")
    return k, c + h


@dene
def ag_bagla(a):
    if not shutil.which("gio"):
        raise Hata(eksik("gvfs-smb"))
    tur, sun, yol = adres(a.get("adres"))
    kul, sifre = str(a.get("kul") or "").strip(), a.get("sifre")
    if "\n" in kul or "\n" in str(sifre or ""):
        raise Hata("Kullanıcı adı ya da şifre geçersiz.")
    alan, _, k2 = kul.replace("/", "\\").rpartition("\\")
    on = (quote(alan or "WORKGROUP") + ";" if tur == "smb" else "") + quote(k2) + "@" if kul else ""
    u = f"{tur}://{on}{sun}/{quote(yol)}"
    if tur == "smb" and not yol:  # yalnız bilgisayar yazıldı: paylaşımlarını göster
        _bagla(u, str(sifre or "") if kul else None)
        k, c, h = calistir("gio", "list", "-u", u, sure=20)
        l = sorted({unquote(x.rstrip("/").rsplit("/", 1)[1]) for x in c.split() if x.count("/") >= 3})
        l = [re.sub(r"^\._", "", x) for x in l if not x.endswith("$")]
        if k and not kul:
            return {"sifre": True}
        if not l:
            raise Hata("Bu bilgisayarda açık paylaşım bulunamadı. Açık, aynı ağda ve paylaşımı açılmış mı?")
        return {"paylasim": l, "sunucu": sun}
    k, t = _bagla(u, str(sifre or "") if kul else None)
    if k and "already mounted" not in t:
        if not kul:
            if re.search(r"No route|refused|timed out|not found|resolve|unreachable|bulunamadı|Yanıt", t, re.I):
                raise Hata("Bilgisayara ulaşılamadı. Açık ve aynı ağda mı?")
            return {"sifre": True}
        if re.search(r"Password|denied|authent|Permission", t, re.I) and "No such" not in t:
            return {"sifre": True, "hata2": "Kullanıcı adı ya da şifre yanlış."}
        if "not supported" in t and "volume" not in t.lower():
            raise Hata(eksik("gvfs-smb"))
        raise Hata("Bağlanılamadı. Adı, şifreyi ve ağı kontrol et.")
    for _ in range(20):
        y = ag_yolu(f"{tur}://{on}{sun}/{quote(yol.split('/')[0])}")
        if y:
            alt = Path(y, *yol.split("/")[1:]) if tur == "smb" else Path(y, yol)
            return {"yol": str(alt if alt.is_dir() else y)}
        time.sleep(.2)
    raise Hata("Bağlandı ama klasörü açılamadı. " + eksik("gvfs-fuse"))


@dene
def ag_ara(_=None):
    """Aynı ağda kendini gösteren bilgisayarlar."""
    l = {}
    for k in ("network:///", "smb:///"):
        _, c, _ = calistir("gio", "list", "-a", "standard::display-name,standard::target-uri", "-u", k, sure=12)
        for s in c.splitlines():
            u = re.search(r"standard::target-uri=(\S+)", s) or re.match(r"(smb://\S+)", s)
            ad = re.search(r"standard::display-name=(.+?)(?: standard::|$)", s)
            m = re.match(r"smb://([^/]+)/?$", unquote(u[1])) if u else None
            if m:
                l.setdefault(m[1].lower(), {"ad": ad[1] if ad else m[1], "adres": "\\\\" + m[1]})
    if shutil.which("avahi-browse"):
        _, c, _ = calistir("avahi-browse", "-rpt", "_smb._tcp", sure=8)
        for s in c.splitlines():
            p = s.split(";")
            if s.startswith("=") and len(p) > 7:
                l.setdefault(p[6].lower(), {"ad": re.sub(r"\\(\d{3})", lambda m: chr(int(m[1])), p[3]),
                                            "adres": "\\\\" + p[6]})
    return {"l": sorted(l.values(), key=lambda q: q["ad"].casefold())}


# ------------------------------------------------------------------ kullanıcı hesapları (AccountsService)
AS, ASY = "org.freedesktop.Accounts", "/org/freedesktop/Accounts"


def _as(yol, arayuz, is_, imza=None, *v, sure=120):
    """Sistem hizmetini çağırır; gerekirse sistem kendi parola penceresini açar."""
    g = json.dumps({"yol": yol, "arayuz": arayuz, "is": is_, "imza": imza, "v": v, "sure": sure})
    _, c, h = calistir(os.environ.get("ZAMAN_PY", "/usr/bin/python3"), str(BURASI / "oturum/hesap.py"),
                       sure=sure + 5, girdi=g)
    try:
        r = json.loads(c)
    except ValueError:
        raise Hata(eksik("python3-gobject-base") if "gi" in h else "Yanıt gelmedi.")
    if "hata" not in r:
        return r["v"]
    t = r["hata"]
    if re.search(r"not provided|ServiceUnknown|activat", t):
        raise Hata(eksik("accountsservice"))
    if re.search(r"NotAuthorized|authoriz|AccessDenied|dismiss|PermissionDenied", t, re.I):
        raise Hata("Parola girilmedi, değişiklik yapılmadı.")
    if re.search(r"exist", t, re.I):
        raise Hata("Bu kullanıcı adı zaten var.")
    raise Hata("Yapılamadı. " + re.sub(r"^GDBus\.Error:[\w.]+: ", "", t)[:200])


def _hesap(yol):
    return _as(yol, "org.freedesktop.DBus.Properties", "GetAll", "(s)", AS + ".User", sure=10)[0]


@dene
def hesaplar(_=None):
    l = []
    for y in _as(ASY, AS, "ListCachedUsers", sure=10)[0]:
        o = _hesap(y)
        if o.get("SystemAccount") or not 1000 <= o.get("Uid", 0) < 60000:
            continue
        r = ""
        try:
            i = QImage(o.get("IconFile", ""))
            r = "" if i.isNull() else _png(i.scaled(64, 64, Qt.AspectRatioMode.KeepAspectRatio,
                                                    Qt.TransformationMode.SmoothTransformation))
        except (OSError, ValueError):
            pass
        l.append({"yol": y, "kul": o["UserName"], "ad": o.get("RealName") or o["UserName"], "uid": o["Uid"],
                  "yonetici": o.get("AccountType") == 1, "resim": r, "ben": o["Uid"] == os.getuid()})
    return {"l": sorted(l, key=lambda q: (not q["ben"], q["ad"].casefold()))}


def _bul(yol):
    q = next((q for q in hesaplar().get("l", []) if q["yol"] == yol), None)
    if not q:
        raise Hata("Kullanıcı bulunamadı.")
    return q


def _karma(s):
    s = str(s)
    if len(s) < 4 or "\n" in s:
        raise Hata("Şifre en az 4 karakter olmalı.")
    k, c, _ = calistir("openssl", "passwd", "-6", "-stdin", girdi=s + "\n", sure=10)
    if k or not c.startswith("$6$"):
        raise Hata(eksik("openssl"))
    return c.strip()


@dene
def hesap_ekle(a):
    kul, ad = str(a.get("kul") or "").strip(), str(a.get("ad") or "").strip()[:80]
    if not re.fullmatch(r"[a-z_][a-z0-9_-]{0,30}", kul):
        raise Hata("Kullanıcı adı küçük harfle başlamalı; yalnız a-z, 0-9, - ve _ olabilir.")
    if re.search(r"[:,\n]", ad):
        raise Hata("Adda : ve , olamaz.")
    s = _karma(a.get("sifre") or "")
    y = _as(ASY, AS, "CreateUser", "(ssi)", kul, ad or kul, 1 if a.get("yonetici") else 0)[0]
    _as(y, AS + ".User", "SetPassword", "(ss)", s, "")
    return {}


@dene
def hesap_yap(a):
    q, U = _bul(a.get("yol")), AS + ".User"
    is_, v = a.get("is"), a.get("v")
    if is_ == "ad":
        v = str(v).strip()[:80]
        if not v or re.search(r"[:,\n]", v):
            raise Hata("Bu ad olmaz.")
        _as(q["yol"], U, "SetRealName", "(s)", v)
    elif is_ == "sifre":
        _as(q["yol"], U, "SetPassword", "(ss)", _karma(v), "")
    elif is_ == "resim":
        i = QImage()
        i.loadFromData(base64.b64decode(str(v).split(",", 1)[-1]))
        if i.isNull():
            raise Hata("Bu dosya resim değil.")
        b = min(i.width(), i.height())
        i = i.copy((i.width() - b) // 2, (i.height() - b) // 2, b, b).scaled(
            256, 256, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        VERI.mkdir(parents=True, exist_ok=True)
        g = VERI / "hesap.png"
        i.save(str(g), "PNG")
        _as(q["yol"], U, "SetIconFile", "(s)", str(g))
    elif is_ == "tur":
        if not v and q["yonetici"] and sum(x["yonetici"] for x in hesaplar()["l"]) < 2:
            raise Hata("Bilgisayarda en az bir yönetici kalmalı.")
        _as(q["yol"], U, "SetAccountType", "(i)", 1 if v else 0)
    elif is_ == "sil":
        if q["ben"]:
            raise Hata("Şu an kullandığın hesap silinemez.")
        if q["yonetici"] and sum(x["yonetici"] for x in hesaplar()["l"]) < 2:
            raise Hata("Son yönetici hesabı silinemez.")
        _as(ASY, AS, "DeleteUser", "(xb)", q["uid"], False)  # klasörü durur
    else:
        raise Hata("Bilinmeyen iş.")
    return {}


# ------------------------------------------------------------------ sürüm paketi
ATLA = {"__pycache__", "_to_delete", ".git"}
ESKI = VERI / "eski-surum"


def surum_oku(metin):
    m = re.search(r'^SURUM = "(\d+(?:\.\d+){1,3})"', metin, re.M)
    return m[1] if m else ""


def dosyalarimiz():
    for y in sorted(BURASI.rglob("*")):
        g = y.relative_to(BURASI)
        if y.is_file() and not y.is_symlink() and not set(g.parts) & ATLA and g.name not in ("tani.txt", "tani.png"):
            yield y, g


def paketle(hedef):
    g = Path(str(hedef) + ".yarim")
    with zipfile.ZipFile(g, "w", zipfile.ZIP_DEFLATED) as z:
        for y, k in dosyalarimiz():
            z.write(y, "zamanda-yolculuk/" + k.as_posix())
    g.replace(hedef)


@dene
def surum_paket(_=None):
    """Projeyi başkasına verilebilecek tek dosya yapar. Ayarlar ve belgeler içine girmez."""
    v = surum_oku((BURASI / "zaman.py").read_text(encoding="utf-8"))
    d = dosyalar.ozel_klasorler().get("DOWNLOAD") or Path.home()
    y = (d if d.is_dir() else Path.home()) / f"zamanda-yolculuk-{v}.zip"
    y = dosyalar.bos_ad(y) if y.exists() else y
    paketle(y)
    return {"yol": str(y), "surum": v}


def paket_bak(yol):
    """Paketi açmadan denetler: (sürüm, [(zip adı, göreli yol)])"""
    y = yol_al(yol)
    try:
        z = zipfile.ZipFile(y)
    except (zipfile.BadZipFile, OSError):
        raise Hata("Bu bir sürüm paketi değil.")
    with z:
        a = [i for i in z.infolist() if not i.is_dir()]
        kok = next((i.filename[:-len("zaman.py")] for i in a if re.fullmatch(r"(?:[^/]+/)?zaman\.py", i.filename)), None)
        if kok is None or len(a) > 3000 or sum(i.file_size for i in a) > 300_000_000:
            raise Hata("Bu bir Zamanda Yolculuk paketi değil.")
        l = []
        for i in a:
            if not i.filename.startswith(kok):
                raise Hata("Paketin içi beklenen gibi değil.")
            g = Path(i.filename[len(kok):])
            if g.is_absolute() or ".." in g.parts or "\\" in i.filename or (i.external_attr >> 16) & 0o170000 == 0o120000:
                raise Hata("Paketin içinde güvenli olmayan bir dosya yolu var.")
            if not set(g.parts) & ATLA:
                l.append((i.filename, g))
        gerek = {"zaman.py", "sistem.py", "kur.sh", "arayuz/index.html", "oturum/baslat.sh", "oturum/yerlestir.sh"}
        if gerek - {g.as_posix() for _, g in l}:
            raise Hata("Pakette eksik dosyalar var.")
        v = surum_oku(z.read(kok + "zaman.py").decode(errors="replace"))
        for n, g in l:
            if g.suffix == ".py":
                try:
                    compile(z.read(n), str(g), "exec")
                except (SyntaxError, ValueError):
                    raise Hata(f"Paketteki {g} bozuk.")
    return v, l


@dene
def surum_bak(yol):
    v, l = paket_bak(yol)
    return {"surum": v, "su_an": surum_oku((BURASI / "zaman.py").read_text(encoding="utf-8")), "sayi": len(l)}


def _sisteme(yol, l):
    """Program sistemde kurulu: yeni sürümü yönetici onayıyla yerlestir.sh yerine koyar."""
    with tempfile.TemporaryDirectory(prefix="zamanda-") as t:
        with zipfile.ZipFile(yol) as z:
            for n, k in l:
                h = Path(t) / k
                h.parent.mkdir(parents=True, exist_ok=True)
                h.write_bytes(z.read(n))
        try:
            c = subprocess.run(["pkexec", "/usr/bin/bash", str(BURASI / "oturum/yerlestir.sh"), t],
                               capture_output=True, text=True, timeout=600, env=ORTAM)
        except FileNotFoundError:
            raise Hata("Yönetici onayı penceresi açılamadı (pkexec yok).")
        except subprocess.TimeoutExpired:
            raise Hata("Onay beklenirken süre doldu, bir şey değişmedi.")
    if c.returncode in (126, 127):
        raise Hata("Onay verilmedi, bir şey değişmedi.")
    if c.returncode:
        raise Hata((c.stdout + c.stderr).strip()[-300:] or "Yeni sürüm kurulamadı.")


def _yerlestir(yol, l):
    """Önce hepsi yan klasöre açılır, sonra tek tek yerine geçer: yarıda kesilirse eski dosya bozulmaz."""
    if not os.access(BURASI, os.W_OK):
        return _sisteme(yol, l)
    g = BURASI / ".yeni-surum"
    shutil.rmtree(g, ignore_errors=True)
    try:
        with zipfile.ZipFile(yol) as z:
            for n, k in l:
                (g / k).parent.mkdir(parents=True, exist_ok=True)
                (g / k).write_bytes(z.read(n))
        for _, k in l:
            h = BURASI / k
            h.parent.mkdir(parents=True, exist_ok=True)
            if h.exists():
                os.chmod(g / k, h.stat().st_mode & 0o777)
            os.replace(g / k, h)
    finally:
        shutil.rmtree(g, ignore_errors=True)


@dene
def surum_kur(yol):
    _, l = paket_bak(yol)
    su = surum_oku((BURASI / "zaman.py").read_text(encoding="utf-8"))
    ESKI.mkdir(parents=True, exist_ok=True)
    paketle(ESKI / f"zamanda-yolculuk-{su}.zip")
    e = sorted(ESKI.glob("*.zip"), key=lambda y: y.stat().st_mtime)
    for y in e[:-3]:  # kendi sakladığımız eski sürümlerin son üçü yeter
        y.unlink()
    _yerlestir(yol_al(yol), l)
    return {}


@dene
def surum_eski(_=None):
    l = sorted(ESKI.glob("*.zip"), key=lambda y: -y.stat().st_mtime) if ESKI.is_dir() else []
    return {"l": [{"ad": y.stem.rsplit("-", 1)[-1], "yol": str(y), "zaman": y.stat().st_mtime} for y in l]}


ISLER = {"d_onizle": onizle, "d_ag_bagla": ag_bagla, "d_ag_ara": ag_ara, "d_hesaplar": hesaplar,
         "d_hesap_ekle": hesap_ekle, "d_hesap_yap": hesap_yap, "d_surum_paket": surum_paket,
         "d_surum_bak": surum_bak, "d_surum_kur": surum_kur, "d_surum_eski": surum_eski}
