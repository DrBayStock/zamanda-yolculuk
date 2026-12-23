# Lisans: GPL-3.0 (LICENSE dosyasına bak)
"""Disk ve bellek biçimlendirme (UDisks2 üzerinden).

Takılan belleklerle birlikte bilgisayardaki boşta duran bölümler de biçimlendirilebilir.
Reddedilenler: sistemin o an kullandığı bölümler (/, /home, /boot, takas...), açılış ve
kurtarma bölümleri, açılışta kendiliğinden bağlananlar ve bilgisi okunamayan aygıtlar.
Her disk için yeni ad bir kez daha yazılarak onaylanır. Arayüzün gösterdiği
bölümle diskteki aynı değilse durur.
"""
import json
import re

from sistem import calistir

UD = "org.freedesktop.UDisks2"
BLOK = "/org/freedesktop/UDisks2/block_devices/"
TURLER = {"exfat": 11, "vfat": 11, "ntfs": 32, "ext4": 16, "btrfs": 255}
KABUL = ("/run/media/", "/media/")
OZEL = {"c12a7328-f81f-11d2-ba4b-00a0c93ec93b": "Açılış bölümü",
        "bc13c2ff-59e6-4262-a352-b275fd6f7172": "Açılış bölümü",
        "21686148-6449-6e6f-744e-656564454649": "Açılış bölümü",
        "e3c9e316-0b5c-4db8-817d-f92df00215ae": "Windows'un ayrılmış bölümü",
        "de94bba4-06d1-4d40-a16a-bfd50179d6ac": "Kurtarma bölümü",
        "0xef": "Açılış bölümü", "0x27": "Kurtarma bölümü"}
AYGIT = r"/dev/(sd[a-z]+\d*|vd[a-z]+\d*|nvme\d+n\d+(p\d+)?|mmcblk\d+(p\d+)?)"


def oku(yol, arayuz, *adlar):
    """UDisks2 özelliklerini okur; biri bile okunamazsa None."""
    s = {}
    for a in adlar:
        k, c, _ = calistir("busctl", "-j", "get-property", UD, yol, f"{UD}.{arayuz}", a)
        try:
            s[a] = json.loads(c)["data"] if not k else None
        except (ValueError, KeyError):
            s[a] = None
        if s[a] is None:
            return None
    return s


def diskler():
    k, c, _ = calistir("lsblk", "-J", "-b", "-o",
                       "NAME,PATH,SIZE,FSTYPE,LABEL,PARTLABEL,UUID,PARTTYPE,MOUNTPOINTS,TYPE,RO,MODEL")
    try:
        return json.loads(c)["blockdevices"] if not k else []
    except (ValueError, KeyError):
        return []


def duzle(d):
    yield d
    for q in d.get("children") or []:
        yield from duzle(q)


def bul(aygit):
    """(aygıtın kendisi, bağlı olduğu diskin tamamı)"""
    for ust in diskler():
        for q in duzle(ust):
            if q.get("path") == aygit:
                return q, ust
    return None, None


def sistem_uuid(hep):
    """Sistemin kullandığı dosya sistemleri; btrfs birkaç bölüme yayılmış olabilir."""
    return {q["uuid"] for ust in hep for q in duzle(ust) if q.get("uuid")
            and any(m and not m.startswith(KABUL) for m in q.get("mountpoints") or [])}


def engel(aygit, hep=None):
    """Biçimlendirmeye engel varsa nedeni, yoksa boş metin."""
    if not re.fullmatch(AYGIT, str(aygit)):
        return "Bu tür bir disk buradan biçimlendirilemez."
    hep = diskler() if hep is None else hep
    q = next((q for ust in hep for q in duzle(ust) if q.get("path") == aygit), None)
    if not q:
        return "Disk bulunamadı, çıkarılmış olabilir."
    if any(m and not m.startswith(KABUL) for p in duzle(q) for m in p.get("mountpoints") or []) \
            or q.get("uuid") and q["uuid"] in sistem_uuid(hep):
        return "Sistem şu an bu bölümü kullanıyor, biçimlendirilemez."
    if q.get("type") not in ("part", "disk") or q.get("children"):
        return "İçinde bölümler var. Bölümleri tek tek biçimlendirebilirsin." \
            if q.get("type") == "disk" else "Bu bölüm şifreli ya da başka bir düzenin parçası."
    if q.get("ro"):
        return "Yazmaya karşı korumalı. Üstünde kilit düğmesi varsa ona bak."
    if (q.get("fstype") or "") in ("swap", "LVM2_member", "linux_raid_member", "zfs_member"):
        return "Sistem bu bölümü kullanıyor olabilir, biçimlendirilemez."
    if (q.get("parttype") or "").lower() in OZEL:
        return OZEL[q["parttype"].lower()] + ", biçimlendirilirse bilgisayar açılmayabilir."
    b = blok(aygit)
    if not b or not str(b["Drive"]).startswith("/org/freedesktop/UDisks2/drives/"):
        return "Diskin bilgisi okunamadı, güvenlik için biçimlendirilmez."
    if b["HintIgnore"] or b["Configuration"]:
        return "Sistem bunu açılışta kendiliğinden kullanıyor, biçimlendirilemez."
    return ""


def blok(aygit):
    return oku(BLOK + aygit[5:], "Block", "HintSystem", "HintIgnore", "ReadOnly", "Drive",
               "Configuration")


def dahili(aygit):
    """Bilgisayarın içindeki disk mi? Emin olunamıyorsa öyle sayılır (uyarı gösterilir)."""
    b = blok(aygit)
    d = oku(b["Drive"], "Drive", "Removable", "ConnectionBus") if b else None
    return not (d and d["Removable"] and not b["HintSystem"])


def onay_adi(q):
    return (q.get("label") or q["path"][5:]).strip()


def liste(_=None):
    """Disk Yöneticisi için bütün diskler ve bölümleri. Yalnız okur."""
    hep, l = diskler(), []
    for ust in hep:
        if not re.fullmatch(AYGIT, ust.get("path") or ""):
            continue
        bol = []
        for q in ust.get("children") or [ust]:
            m = next((x for p in duzle(q) for x in p.get("mountpoints") or [] if x), "")
            fs = q.get("fstype") or ""
            bol.append({"aygit": q["path"], "boy": int(q.get("size") or 0), "fs": fs, "yol": m,
                        "ad": q.get("label") or OZEL.get((q.get("parttype") or "").lower())
                        or q.get("partlabel") or "",
                        "engel": engel(q["path"], hep),
                        "acilir": bool(fs) and fs not in ("swap", "LVM2_member", "crypto_LUKS")
                        and not q.get("children")})
        l.append({"aygit": ust["path"], "ad": (ust.get("model") or "").strip() or ust["path"][5:],
                  "boy": int(ust.get("size") or 0), "dahili": dahili(ust["path"]), "bol": bol})
    return {"l": l}


def kimlik(q, ust):
    return "|".join(str(x or "").strip() for x in (
        q.get("path"), q.get("size"), q.get("uuid"), q.get("label"), ust.get("model")))


def bilgi(aygit):
    """Biçimlendirme penceresinin göstereceği bilgi."""
    h = engel(aygit)
    if h:
        return {"hata": h}
    q, ust = bul(aygit)
    tur = [t for t in TURLER if can(t)]
    if not tur:
        return {"hata": "Biçimlendirme araçları bulunamadı (exfatprogs, dosfstools)."}
    return {"kimlik": kimlik(q, ust), "boy": int(q.get("size") or 0), "ad": q.get("label") or "",
            "model": (ust.get("model") or "").strip(), "fs": q.get("fstype") or "", "aygit": aygit,
            "turler": tur, "dahili": dahili(aygit), "yaz": onay_adi(q)}


def can(t):
    k, c, _ = calistir("busctl", "-j", "call", UD, "/org/freedesktop/UDisks2/Manager",
                       f"{UD}.Manager", "CanFormat", "s", t)
    try:
        return not k and json.loads(c)["data"][0][0] is True
    except (ValueError, KeyError, IndexError, TypeError):
        return False


DEGISMIS = "Disk bu arada değişmiş. Hiçbir şey silinmedi, baştan dene."


def etiket(ad, tur):
    """Adı biçimin izin verdiği hâle getirir (arayüzdeki bcet ile aynı kurallar)."""
    ad = re.sub(r'[\x00-\x1f"*/:<>?\\|+,;=\[\].]' if tur in ("vfat", "exfat") else r"[\x00-\x1f/\\]",
                "", str(ad)).strip()
    if tur == "vfat":  # yalnız büyük harf ve İngilizce harfler
        for a, b in zip("ğüşıöçĞÜŞİÖÇ", "GUSIOCGUSIOC"):
            ad = ad.replace(a, b)
        ad = ad.upper().encode("ascii", "ignore").decode()
    bayt = tur in ("ext4", "btrfs")
    while len(ad.encode("utf-8" if bayt else "utf-16-le")) > TURLER[tur] * (1 if bayt else 2):
        ad = ad[:-1]
    return ad.strip()


def bicimle(a):
    aygit, tur = a["aygit"], a["tur"]
    if tur not in TURLER:
        return {"hata": "Bilinmeyen biçim."}
    if a.get("onay") is not True:
        return {"hata": "Onay verilmedi."}
    h = engel(aygit)
    if h:
        return {"hata": h}
    q, ust = bul(aygit)
    if kimlik(q, ust) != a.get("kimlik"):
        return {"hata": DEGISMIS}
    if str(a.get("yaz") or "").strip() != (str(a.get("ad") or "").strip() or onay_adi(q)):
        return {"hata": "Onay için yazdığın ad yeni adla aynı değil. Hiçbir şey silinmedi."}
    if any(q.get("mountpoints") or []):
        k, _, h = calistir("udisksctl", "unmount", "-b", aygit, sure=60)
        if k:
            return {"hata": "Disk şu an kullanılıyor. İçindeki açık dosyaları kapatıp yeniden dene."}
        q, ust = bul(aygit)  # çözülürken değişmiş olmasın
        if engel(aygit) or kimlik(q, ust) != a["kimlik"]:
            return {"hata": DEGISMIS}
    sec = ["label", "s", etiket(a.get("ad") or "", tur), "update-partition-type", "b", "true"]
    if tur in ("ext4", "btrfs"):
        sec += ["take-ownership", "b", "true"]
    k, c, h = calistir("busctl", "--timeout=900", "call", UD, BLOK + aygit[5:], f"{UD}.Block",
                       "Format", "sa{sv}", tur, str(len(sec) // 3), *sec, sure=905)
    if k:
        h = (h or c).strip().splitlines()
        return {"hata": "İzin verilmedi." if h and re.search("authoriz|dismissed", h[-1], re.I)
                else "Biçimlendirilemedi. " + (h[-1] if h else "")}
    return {}
