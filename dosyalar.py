# Lisans: GPL-3.0 (LICENSE dosyasına bak)
"""Dosya Yöneticisi'nin gerçek dosya işlemleri.

Kurallar: kalıcı silme yoktur, silinen her şey çöp kutusuna gider. Aynı adda bir şey varsa
kullanıcı seçmeden üstüne yazılmaz. Taşımada özgün dosya, kopyası tamamlanmadan silinmez.
"""
import base64
import errno
import json
import os
import re
import shutil
import stat
import tarfile
import threading
import time
import uuid
import zipfile
import zlib
from pathlib import Path
from urllib.parse import unquote

import masaustu
from sistem import calistir

EN_COK = 5000


class Hata(Exception):
    pass


def acikla(h):
    if isinstance(h, Hata):
        return str(h)
    return {errno.EACCES: "Buna iznin yok.", errno.EPERM: "Buna iznin yok.",
            errno.ENOSPC: "Yer kalmadı.", errno.ENOENT: "Bulunamadı, silinmiş ya da taşınmış olabilir.",
            errno.EROFS: "Burası salt okunur.", errno.EEXIST: "Bu adda bir şey zaten var.",
            errno.ENAMETOOLONG: "Ad çok uzun.", errno.EBUSY: "Şu an kullanılıyor.",
            errno.ENOTEMPTY: "Klasör boş değil."}.get(getattr(h, "errno", 0),
                                                      f"Yapılamadı: {getattr(h, 'strerror', None) or h}")


def dene(f):
    """Hatayı kullanıcının anlayacağı {"hata": ...} yanıtına çevirir."""
    def ic(a=None):
        try:
            return f(a)
        except (OSError, Hata, shutil.Error) as h:
            return {"hata": acikla(h)}
    ic.__name__ = f.__name__
    return ic


def yol_al(s):
    y = Path(str(s))
    if not y.is_absolute() or "\0" in str(s):
        raise Hata("Geçersiz konum.")
    return Path(os.path.normpath(y))


def ad_al(s):
    s = str(s).strip()
    if not s or s in (".", "..") or "/" in s or "\0" in s:
        raise Hata("Bu ad kullanılamaz. Adın içinde / olamaz.")
    return s


# ------------------------------------------------------------------ okuma
@dene
def liste(a):
    y, gizli = yol_al(a["yol"]), bool(a.get("gizli"))
    l, n = [], 0
    with os.scandir(y) as d:
        for e in d:
            if not gizli and e.name.startswith("."):
                continue
            n += 1
            if len(l) >= EN_COK:
                continue
            try:
                s = e.stat(follow_symlinks=False)
                k = e.is_dir()
                if e.is_symlink() and not k:
                    s = e.stat()
            except OSError:
                s, k = None, False
            l.append({"ad": e.name, "klasor": k, "boy": s.st_size if s and not k else 0,
                      "tarih": s.st_mtime if s else 0, "bag": e.is_symlink(),
                      "izin": stat.filemode(s.st_mode)[1:] if s else "",
                      "calisir": bool(s and not k and s.st_mode & 0o111)})
    try:
        u = shutil.disk_usage(y)
        yer = {"bos": u.free, "toplam": u.total}
    except OSError:
        yer = None
    return {"yol": str(y), "l": l, "yer": yer, "fazla": max(0, n - len(l)),
            "yazilir": os.access(y, os.W_OK)}


@dene
def agac(a):
    y, gizli = yol_al(a["yol"]), bool(a.get("gizli"))
    l = []
    with os.scandir(y) as d:
        for e in d:
            if (gizli or not e.name.startswith(".")) and e.is_dir(follow_symlinks=False):
                l.append({"ad": e.name, "alt": alt_var(e.path, gizli)})
    return {"l": sorted(l, key=lambda q: q["ad"].casefold())[:EN_COK]}


def alt_var(y, gizli):
    try:
        with os.scandir(y) as d:
            return any((gizli or not e.name.startswith(".")) and e.is_dir(follow_symlinks=False)
                       for e in d)
    except OSError:
        return False


def ozel_klasorler():
    ev, l = Path.home(), {}
    try:
        for s in (ev / ".config/user-dirs.dirs").read_text(encoding="utf-8").splitlines():
            if s.startswith("XDG_") and "=" in s:
                k, v = s.split("=", 1)
                l[k[4:-4]] = Path(v.strip().strip('"').replace("$HOME", str(ev)))
    except OSError:
        pass
    return l


@dene
def suruculer(_=None):
    """3.1'deki sürücü çubuğu: bilgisayar, ev klasörü ve takılı bellekler."""
    ev = Path.home()
    l = [{"ad": "Bilgisayar", "yol": "/", "tur": "disk"}, {"ad": "Ev", "yol": str(ev), "tur": "ev"}]
    k, c, _ = calistir("lsblk", "-J", "-o",
                       "NAME,PATH,LABEL,FSTYPE,SIZE,MOUNTPOINT,RM,HOTPLUG,TYPE,MODEL")
    try:
        ust = json.loads(c)["blockdevices"] if not k else []
    except (ValueError, KeyError):
        ust = []

    l += telefonlar()
    import genel
    l += genel.ag_suruculer()

    def gez(d, cikar, model):
        cikar = cikar or bool(d.get("rm")) or bool(d.get("hotplug"))
        model = d.get("model") or model
        m, fs = d.get("mountpoint"), d.get("fstype")
        if fs and fs not in ("swap", "crypto_LUKS", "LVM2_member", "zfs_member") and \
                (cikar or (m or "").startswith(("/run/media/", "/media/", "/mnt"))):
            l.append({"ad": d.get("label") or (model or "").strip() or f'{d.get("size", "")} disk',
                      "yol": m or "", "tur": "cd" if d.get("type") == "rom" else "usb",
                      "aygit": d.get("path") or "/dev/" + d["name"],
                      "bicim": d.get("type") in ("part", "disk")})
        for q in d.get("children") or []:
            gez(q, cikar, model)
    for d in ust:
        gez(d, False, "")
    kis = [{"ad": p.name, "yol": str(p)} for a, p in ozel_klasorler().items()
           if a in ("DESKTOP", "DOCUMENTS", "DOWNLOAD", "MUSIC", "PICTURES", "VIDEOS")
           and p.is_dir() and p != ev]
    return {"l": l, "kisayol": kis, "ev": str(ev)}


def gvfs():
    return Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}") / "gvfs"


def telefonlar():
    """Kabloyla takılan telefon ve tabletler (MTP); gvfs üzerinden klasör gibi görünür."""
    k, c, _ = calistir("gio", "mount", "-li", sure=6)
    l, ad = {}, ""
    for s in (c.splitlines() if not k else []):
        t = s.strip()
        if m := re.match(r"(Volume|Mount)\(\d+\): (.+?)(?: -> (\S+))?$", t):
            ad = m[2]
            u = m[3] or ""
        elif t.startswith("activation_root="):
            u = t.split("=", 1)[1]
        else:
            continue
        if re.match(r"(mtp|gphoto2)://", u):
            u = u.rstrip("/") + "/"
            y = gvfs() / f'{u.split(":", 1)[0]}:host={u.split("://", 1)[1].rstrip("/")}'
            l[u] = {"ad": ad, "yol": str(y) if y.is_dir() else "", "tur": "tel", "aygit": u}
    return list(l.values())


def aygit_bul(a):
    l = suruculer()
    return next((q for q in l.get("l", []) if q.get("aygit") and q["aygit"] == a), None)


@dene
def tak(a):
    if not aygit_bul(a) and not re.fullmatch(r"/dev/(sd[a-z]+|vd[a-z]+|nvme\d+n\d+p|mmcblk\d+p)\d*",
                                             str(a)):
        raise Hata("Sürücü bulunamadı, çıkarılmış olabilir.")
    tel = "://" in a
    k, c, h = calistir("gio", "mount", a, sure=60) if tel else \
        calistir("udisksctl", "mount", "-b", a, sure=60)
    q = aygit_bul(a)
    if tel and not (q and q["yol"]):
        raise Hata("Telefon açılamadı. Kilidini aç, bildirimlerinden USB için "
                   "“Dosya aktarımı”nı seç ve yeniden dene.")
    if k and not (q and q["yol"]):
        raise Hata("Sürücü açılamadı. " + (h.strip().splitlines() or [""])[-1])
    return {"yol": q["yol"] if q else ""}


@dene
def cikar(a):
    if not aygit_bul(a):
        raise Hata("Sürücü bulunamadı.")
    k, _, h = calistir("gio", "mount", "-u", a, sure=60) if "://" in a else \
        calistir("udisksctl", "unmount", "-b", a, sure=60)
    if k:
        raise Hata("Çıkarılamadı, içindeki bir dosya açık olabilir." if "busy" in h.lower()
                   else "Çıkarılamadı. " + (h.strip().splitlines() or [""])[-1])
    return {}


@dene
def disk(a):
    """Bir konumun bulunduğu diskin doluluğu, dosya sistemi ve aygıtı."""
    y = yol_al(a)
    u, gercek, en = shutil.disk_usage(y), os.path.realpath(y), ("", "", "", "")
    for s in Path("/proc/self/mounts").read_text(errors="replace").splitlines():
        aygit, yer, fs, sec = s.split(" ")[:4]
        yer = yer.replace("\\040", " ")
        if (gercek + "/").startswith(yer.rstrip("/") + "/") and len(yer) >= len(en[1]):
            en = (aygit, yer, fs, sec)
    return {"dolu": u.used, "bos": u.free, "toplam": u.total, "aygit": en[0], "fs": en[2],
            "salt": "ro" in en[3].split(",")}


@dene
def ozellik(a):
    """Seçilenlerin toplam boyutu; çok büyük klasörde 8 saniyede durur."""
    bit, boy, dosya, klasor, tam = time.monotonic() + 8, 0, 0, 0, True
    yollar = [yol_al(p) for p in a]
    for y in yollar:
        if y.is_dir() and not y.is_symlink():
            klasor += 1
            for kok, k, d in os.walk(y):
                klasor += len(k)
                for q in d:
                    try:
                        boy += os.lstat(os.path.join(kok, q)).st_size
                        dosya += 1
                    except OSError:
                        pass
                if time.monotonic() > bit:
                    tam = False
                    break
        else:
            boy += y.lstat().st_size
            dosya += 1
    c = {"boy": boy, "dosya": dosya, "klasor": klasor, "tam": tam}
    if len(yollar) == 1:
        s = yollar[0].lstat()
        try:
            sahip = yollar[0].owner()
        except (KeyError, OSError):
            sahip = str(s.st_uid)
        c |= {"tarih": s.st_mtime, "izin": stat.filemode(s.st_mode), "sahip": sahip,
              "hedef": os.readlink(yollar[0]) if yollar[0].is_symlink() else ""}
    return c


@dene
def ara(a):
    """Ada göre arar; en çok 500 sonuç, en çok 15 saniye."""
    kok, q, bit, l = yol_al(a["yol"]), str(a["ad"]).casefold(), time.monotonic() + 15, []
    gizli = bool(a.get("gizli"))
    for d, k, f in os.walk(kok):
        if not gizli:
            k[:] = [x for x in k if not x.startswith(".")]
        for x, kl in [(x, True) for x in k] + [(x, False) for x in f]:
            if q in x.casefold() and (gizli or not x.startswith(".")):
                l.append({"ad": x, "yol": d, "klasor": kl})
        if len(l) >= 500 or time.monotonic() > bit:
            return {"l": l[:500], "tam": False}
    return {"l": l, "tam": True}


# ------------------------------------------------------------------ değiştirme
@dene
def yeni_klasor(a):
    y = yol_al(a["yol"]) / ad_al(a["ad"])
    y.mkdir()
    return {"yol": str(y)}


@dene
def adlandir(a):
    y = yol_al(a["yol"])
    h = y.parent / ad_al(a["ad"])
    if h == y:
        return {}
    ayni = os.path.lexists(h) and os.path.samestat(os.lstat(h), os.lstat(y))
    if os.path.lexists(h) and not ayni:
        raise Hata(f"“{h.name}” adında bir şey zaten var.")
    os.rename(y, h)
    return {"yol": str(h)}


def korunan(y, ev=None):
    """Kök, ev klasörü ve onun üstündekiler çöpe atılamaz, taşınamaz. Yalnız bakar."""
    ev = ev or Path.home()
    return y == Path("/") or ev.is_relative_to(y)


@dene
def cope(a):
    """Çöp kutusuna gönderir (gio trash); çöpe gidemeyen dosya olduğu yerde kalır."""
    yollar = [yol_al(p) for p in a]
    for y in yollar:  # biri bile korunuyorsa hiçbirine dokunma
        if korunan(y):
            raise Hata(f"“{y}” silinemez.")
    kalan, neden = [], ""
    for y in yollar:
        k, _, h = calistir("gio", "trash", "--", str(y), sure=60)
        if k:
            kalan.append(y.name)
            neden = h.strip()
    if kalan:
        raise Hata(f"Çöpe atılamadı: {', '.join(kalan[:5])}. "
                   + ("Buna iznin yok." if "ermission" in neden
                      else "Bu sürücüde çöp kutusu olmayabilir."))
    return {}


@dene
def cakisan(a):
    """Hedefte aynı adda olanlar; arayüz bunları kullanıcıya sorar."""
    h = yol_al(a["hedef"])
    return {"l": [Path(p).name for p in a["l"]
                  if os.path.lexists(h / Path(p).name) and Path(p).parent != h]}


def bos_ad(y):
    """rapor.txt varsa rapor (2).txt"""
    govde, uz = (y.stem, y.suffix) if not y.is_dir() else (y.name, "")
    n = 2
    while os.path.lexists(y.with_name(f"{govde} ({n}){uz}")):
        n += 1
    return y.with_name(f"{govde} ({n}){uz}")


class Tasiyici:
    """Kopyalama ve taşıma. ilerle(yuzde, ad) ile haber verir, dur olayıyla kesilir."""

    def __init__(self, tasi, cakisma, ilerle, dur):
        self.tasi, self.cakisma, self.ilerle, self.dur = tasi, cakisma, ilerle, dur
        self.toplam = self.biten = 0
        self.son = 0.0
        self.atlanan = []

    def bak(self, ad, n=0):
        self.biten += n
        if self.dur.is_set():
            raise Hata("Durduruldu.")
        s = time.monotonic()
        if s - self.son > .15:
            self.son = s
            self.ilerle(min(99, round(self.biten / self.toplam * 100)) if self.toplam else 0, ad)

    @staticmethod
    def boyut(y):
        if y.is_symlink() or not y.is_dir():
            return y.lstat().st_size
        return sum(os.lstat(os.path.join(k, f)).st_size for k, _, d in os.walk(y) for f in d)

    def calis(self, kaynaklar, hedef):
        if not hedef.is_dir():
            raise Hata("Hedef klasör bulunamadı.")
        gercek = hedef.resolve()
        for k in kaynaklar:
            if not os.path.lexists(k):
                raise Hata(f"“{k.name}” bulunamadı.")
            if self.tasi and korunan(k):
                raise Hata(f"“{k}” taşınamaz.")
            if k.is_dir() and not k.is_symlink() and gercek.is_relative_to(k.resolve()):
                raise Hata(f"“{k.name}” kendi içine konamaz.")
        ayni_disk = all(os.lstat(k).st_dev == os.stat(hedef).st_dev for k in kaynaklar)
        if not (self.tasi and ayni_disk):
            self.toplam = sum(self.boyut(k) for k in kaynaklar)
            u = shutil.disk_usage(hedef)  # telefonlar yer bilgisini vermeyebilir (toplam 0)
            if u.total and self.toplam > u.free:
                raise Hata("Hedefte yeterli yer yok.")
        for k in kaynaklar:
            h = hedef / k.name
            if k.parent.resolve() == gercek:
                if self.tasi:
                    continue
                h = bos_ad(h)  # aynı klasöre kopya: yanına (2) olarak
            self.bir(k, h)
        return {"atlanan": self.atlanan[:20]}

    def bir(self, k, h):
        """k'yi h olarak yazar. Taşımada, k ancak yerine tam olarak yazıldıysa silinir."""
        self.bak(k.name)
        klasor = k.is_dir() and not k.is_symlink()
        if os.path.lexists(h):
            if klasor and h.is_dir() and not h.is_symlink() and self.cakisma != "ikisi":
                self.icerik(k, h)  # klasörler birleşir, içindekilerde aynı kural geçer
                return
            if self.cakisma == "ikisi":
                h = bos_ad(h)
            elif self.cakisma != "degistir":
                self.atlanan.append(k.name)
                return
            elif klasor or h.is_dir() and not h.is_symlink():
                raise Hata(f"“{h.name}” hem dosya hem klasör, değiştirilemez.")
        if self.tasi:
            try:
                os.replace(k, h)
                return
            except OSError as e:
                if e.errno != errno.EXDEV:
                    raise
        if klasor:
            h.mkdir()
            self.icerik(k, h)
            try:
                shutil.copystat(k, h)
            except OSError:
                pass
        else:
            self.dosya(k, h)
            if self.tasi:
                os.unlink(k)

    def icerik(self, k, h):
        for q in sorted(k.iterdir()):
            self.bir(q, h / q.name)
        if self.tasi:
            try:
                k.rmdir()  # yalnız boşaldıysa
            except OSError:
                pass

    def dosya(self, k, h):
        s, tam = k.lstat(), False
        g = h.with_name(f".{uuid.uuid4().hex}.yarim")  # yarım kalırsa eski dosya bozulmaz
        if stat.S_ISLNK(s.st_mode):
            os.symlink(os.readlink(k), g)
            os.replace(g, h)
            return
        if not stat.S_ISREG(s.st_mode):
            raise Hata(f"“{k.name}” kopyalanabilen bir dosya değil.")
        if gvfs() in h.parents:  # telefonda yarım dosya yeniden adlandırılamaz, doğrudan yazılır
            g = h
        try:
            with open(k, "rb") as a, open(g, "wb" if g == h else "xb") as b:
                while p := a.read(1 << 20):
                    b.write(p)
                    self.bak(k.name, len(p))
                b.flush()
                if g != h:
                    os.fsync(b.fileno())
            tam = True
            try:
                shutil.copystat(k, g)
            except OSError:
                pass
            if g != h:
                os.replace(g, h)
        finally:
            if not (g == h and tam) and os.path.lexists(g):
                os.unlink(g)


DURDUR = threading.Event()
KILIT = threading.Lock()


def aktar(a, ilerle=lambda y, ad: None):
    if a.get("cakisma") not in (None, "atla", "degistir", "ikisi"):
        return {"hata": "Geçersiz seçim."}
    if not KILIT.acquire(blocking=False):
        return {"hata": "Başka bir kopyalama sürüyor, bitmesini bekle."}
    try:
        DURDUR.clear()
        t = Tasiyici(bool(a["tasi"]), a.get("cakisma") or "atla", ilerle, DURDUR)
        return dene(lambda _: t.calis([yol_al(p) for p in a["l"]], yol_al(a["hedef"])))()
    finally:
        KILIT.release()


def durdur(_=None):
    DURDUR.set()
    return {}


# ------------------------------------------------------------------ açma
@dene
def bak_ac(a):
    """Açılacak dosyanın türünü söyler; tanınmayan kısayolda komutu gösterir."""
    y = yol_al(a)
    if not y.exists():
        raise Hata("Bulunamadı, silinmiş ya da taşınmış olabilir.")
    if y.suffix == ".desktop" and y.is_file():
        o = masaustu.oge(y, "tr_TR")
        if o["tur"] == "program":
            return {"tur": "program", "guven": o["guven"], "komut": o["komut"], "ad": o["ad"]}
    return {"tur": "dosya"}


# ------------------------------------------------------------------ zip ve arşivler
ARSIV = (".zip", ".tar", ".tgz", ".tbz", ".tbz2", ".txz", ".tar.gz", ".tar.bz2", ".tar.xz")


class Paket(Tasiyici):
    """Sıkıştırma ve çıkarma; ilerleme ile durdurma Tasiyici'nin kurallarıyla."""

    def __init__(self, ilerle, dur):
        super().__init__(False, "atla", ilerle, dur)

    def sikistir(self, kaynaklar, yer, ad):
        for k in kaynaklar:
            if not os.path.lexists(k):
                raise Hata(f"“{k.name}” bulunamadı.")
        h = yer / ad
        if os.path.lexists(h):
            h = bos_ad(h)
        self.toplam = sum(self.boyut(k) for k in kaynaklar)
        g = yer / f".{uuid.uuid4().hex}.yarim"
        try:
            with open(g, "xb") as cikti, \
                    zipfile.ZipFile(cikti, "w", zipfile.ZIP_DEFLATED, strict_timestamps=False) as z:
                for k in kaynaklar:
                    self.ekle(z, k, k.name, g)
            os.replace(g, h)
        finally:
            if os.path.lexists(g):
                os.unlink(g)
        return {"yol": str(h), "atlanan": self.atlanan[:20]}

    def ekle(self, z, k, ad, g):
        self.bak(k.name)
        if k == g:
            return
        if k.is_symlink():  # bağlantı başka yeri gösterebilir, içeriği alınmaz
            self.atlanan.append(k.name)
        elif k.is_dir():
            z.write(k, ad + "/")
            for q in sorted(k.iterdir()):
                self.ekle(z, q, f"{ad}/{q.name}", g)
        elif k.is_file():
            b = zipfile.ZipInfo.from_file(k, ad, strict_timestamps=False)
            b.compress_type = zipfile.ZIP_DEFLATED
            with open(k, "rb") as a, z.open(b, "w", force_zip64=b.file_size > 1 << 30) as c:
                while p := a.read(1 << 20):
                    c.write(p)
                    self.bak(k.name, len(p))
        else:
            self.atlanan.append(k.name)

    @staticmethod
    def govde(ad):
        for u in sorted(ARSIV, key=len, reverse=True):
            if ad.lower().endswith(u) and len(ad) > len(u):
                return ad[:-len(u)]
        return ""

    def cikar(self, y, kok=None):
        kok = kok or y.parent
        if not kok.is_dir():
            raise Hata("Aktarılacak klasör bulunamadı.")
        ad = self.govde(y.name)
        if not ad:
            raise Hata("Bu arşiv türü burada açılmıyor. Kendi programıyla aç (örneğin Ark).")
        h = kok / ad
        if os.path.lexists(h):
            n = 2
            while os.path.lexists(kok / f"{ad} ({n})"):
                n += 1
            h = kok / f"{ad} ({n})"
        g = kok / f".{uuid.uuid4().hex}.yarim"
        g.mkdir()
        try:
            (self.zipten if y.suffix.lower() == ".zip" else self.tardan)(y, g)
            os.rename(g, h)
        except (zipfile.BadZipFile, tarfile.TarError, zlib.error, EOFError, NotImplementedError):
            raise Hata("Arşiv bozuk ya da desteklenmeyen biçimde.") from None
        except RuntimeError:
            raise Hata("Bu arşiv parolalı. Kendi programıyla aç (örneğin Ark).") from None
        finally:
            if os.path.lexists(g):
                shutil.rmtree(g, ignore_errors=True)  # yalnız kendi yarım klasörümüz
        return {"yol": str(h), "atlanan": self.atlanan[:20]}

    def yer_var(self, y, boy):
        self.toplam = boy
        if boy > shutil.disk_usage(y).free:
            raise Hata("Yeterli yer yok.")

    def zipten(self, y, g):
        with zipfile.ZipFile(y) as z:
            l = z.infolist()
            self.yer_var(g, sum(q.file_size for q in l))
            for q in l:
                p = [x for x in q.filename.replace("\\", "/").split("/") if x not in ("", ".")]
                if not p or ".." in p or stat.S_ISLNK(q.external_attr >> 16):
                    if p:  # klasörün dışına çıkan ya da bağlantı olan öge alınmaz
                        self.atlanan.append(p[-1])
                    continue
                h = g.joinpath(*p)
                if q.is_dir():
                    h.mkdir(parents=True, exist_ok=True)
                    continue
                h.parent.mkdir(parents=True, exist_ok=True)
                with z.open(q) as a, open(h, "wb") as b:
                    while v := a.read(1 << 20):
                        b.write(v)
                        self.bak(h.name, len(v))
                try:
                    t = time.mktime((*q.date_time, 0, 0, -1))
                    os.utime(h, (t, t))
                except (ValueError, OverflowError, OSError):
                    pass
                if q.external_attr >> 16 & 0o111:
                    h.chmod(h.stat().st_mode | 0o111 & ~UMASK)

    def tardan(self, y, g):
        with tarfile.open(y) as t:
            l = t.getmembers()
            self.yer_var(g, sum(q.size for q in l))
            for q in l:
                self.bak(q.name, q.size)
                try:
                    t.extract(q, g, filter="data")  # dışarı çıkan yollar ve aygıtlar reddedilir
                except tarfile.FilterError:
                    self.atlanan.append(q.name)


UMASK = os.umask(0o022)
os.umask(UMASK)


def paketle(is_, ilerle):
    """Kopyalama ile aynı anda çalışmaz; durdurma düğmesi ortaktır."""
    if not KILIT.acquire(blocking=False):
        return {"hata": "Başka bir dosya işi sürüyor, bitmesini bekle."}
    try:
        DURDUR.clear()
        return dene(lambda _: is_(Paket(ilerle, DURDUR)))()
    finally:
        KILIT.release()


def zipla(a, ilerle=lambda y, ad: None):
    y = Path(os.path.realpath(str(a["yer"])))
    if a.get("yedek"):
        if not y.is_dir():
            return {"hata": "Seçtiğin yer bulunamadı, disk çıkarılmış olabilir."}
        for q in a["l"]:
            if y.is_relative_to(os.path.realpath(str(q))) and os.path.isdir(str(q)):
                return {"hata": "Yedek, yedeklenen klasörün kendi içine konamaz. Başka bir yer seç."}
    return paketle(lambda p: p.sikistir([yol_al(q) for q in a["l"]], yol_al(a["yer"]),
                                        ad_al(a["ad"])), ilerle)


def arsiv_ac(a, ilerle=lambda y, ad: None):
    """a: arşivin yolu ya da {"yol", "hedef"}; hedef yoksa arşivin yanına çıkar."""
    if isinstance(a, dict):
        return paketle(lambda p: p.cikar(yol_al(a["yol"]), yol_al(a["hedef"])), ilerle)
    return paketle(lambda p: p.cikar(yol_al(a)), ilerle)


# ------------------------------------------------------------------ çöpten geri alma
def en_yeni(l):
    """Aynı yoldan birkaç kez atılmışsa en son atılanı seçer; hangisi belli değilse None."""
    if len(l) < 2:
        return l[0] if l else None
    kok = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "Trash/info"
    t = {}
    for u in l:
        try:
            m = (kok / (unquote(u.rsplit("/", 1)[1]) + ".trashinfo")).read_text()
            t[u] = next(s for s in m.splitlines() if s.startswith("DeletionDate="))
        except (OSError, StopIteration, UnicodeError):
            return None
    return max(t, key=t.get)


@dene
def geri(a):
    """Az önce çöpe atılanları eski yerine döndürür. Yerinde aynı adda bir şey varsa dokunmaz."""
    k, c, _ = calistir("gio", "trash", "--list", sure=30)
    if k:
        raise Hata("Çöp kutusu okunamadı.")
    cop = {}
    for s in c.splitlines():
        u, _, y = s.partition("\t")
        cop.setdefault(y, []).append(u)
    kalan = []
    for p in a:
        y = str(yol_al(p))
        u = en_yeni(cop.get(y, []))
        if os.path.lexists(y) or not u:
            kalan.append(Path(y).name)
            continue
        if calistir("gio", "trash", "--restore", u, sure=60)[0]:
            kalan.append(Path(y).name)
    return {"atlanan": kalan}


# ------------------------------------------------------------------ resimler
RESIM = {".png": "png", ".jpg": "jpeg", ".jpeg": "jpeg", ".gif": "gif", ".webp": "webp",
         ".bmp": "bmp", ".svg": "svg+xml", ".ico": "x-icon", ".avif": "avif"}


@dene
def resimler(a):
    """Verilen resmin klasöründeki (boşsa Resimler klasöründeki) resimler."""
    y = yol_al(a) if a else ozel_klasorler().get("PICTURES", Path.home() / "Resimler")
    kok = y if y.is_dir() else y.parent
    if not kok.is_dir():
        return {"l": []}
    l = [p for p in kok.iterdir() if p.suffix.lower() in RESIM and not p.name.startswith(".")
         and p.is_file()]
    l.sort(key=lambda p: p.name.casefold())
    return {"l": [{"ad": p.name, "yol": str(p), "src": p.as_uri()} for p in l[:3000]]}


@dene
def resim(a):
    y = yol_al(a)
    if y.suffix.lower() not in RESIM or not y.is_file():
        raise Hata("Bu dosya resim değil.")
    if y.stat().st_size > 60_000_000:
        raise Hata("Resim çok büyük.")
    return {"src": f"data:image/{RESIM[y.suffix.lower()]};base64,"
                   + base64.b64encode(y.read_bytes()).decode()}


ISLER = {"d_geri": geri, "d_resimler": resimler, "d_resim": resim, "d_liste": liste, "d_agac": agac, "d_surucu": suruculer, "d_tak": tak, "d_cikar": cikar,
         "d_disk": disk, "d_ozellik": ozellik, "d_ara": ara, "d_klasor": yeni_klasor, "d_ad": adlandir,
         "d_cop": cope, "d_cakisan": cakisan, "d_durdur": durdur, "d_bak": bak_ac}
