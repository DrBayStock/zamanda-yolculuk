# Lisans: GPL-3.0 (LICENSE dosyasına bak)
"""Linux'un paket yöneticisi: dnf (Fedora), apt (Debian, Ubuntu, Mint), pacman (Arch, Manjaro),
zypper (openSUSE). Bakmak yetki istemez; değiştiren komutlar burada yalnız yazılır, çalıştırılmaz."""
import re
import shlex
import shutil
import time
import xml.etree.ElementTree as ET
from pathlib import Path

from sistem import calistir

AD = {"dnf": "dnf", "apt": "apt-get", "pacman": "pacman", "zypper": "zypper"}
AILE = {"dnf": ("fedora", "rhel", "centos"), "apt": ("debian", "ubuntu"), "pacman": ("arch",),
        "zypper": ("suse", "opensuse")}
# Fedora'daki ad -> ötekilerdeki ad (yazmayanlar her yerde aynı)
ESLES = {
    "python3-pyqt6-webengine": {"apt": "python3-pyqt6.qtwebengine", "pacman": "python-pyqt6-webengine",
                                "zypper": "python3-PyQt6-WebEngine"},
    "ffmpeg-free": {"apt": "ffmpeg", "pacman": "ffmpeg", "zypper": "ffmpeg"},
    "gvfs-smb": {"apt": "gvfs-backends", "zypper": "gvfs-backend-samba"},
    "bluez-obexd": {"pacman": "bluez-obex"},
    "gvfs-mtp": {"apt": "gvfs-backends", "zypper": "gvfs-backends"},
    "python3-gobject-base": {"apt": "python3-gi", "pacman": "python-gobject", "zypper": "python3-gobject"},
    "pulseaudio-utils": {"pacman": "libpulse"},
}
YENIDEN = re.compile(r"kernel(-core|-default)?$|linux(-lts|-zen|-hardened)?$|linux\d+$|linux-image|glibc$|libc6$|"
                     r"systemd$|dbus(-broker)?$|linux-firmware$|mesa-dri|akmod-nvidia$|"
                     r"xorg-x11-drv-nvidia$|nvidia(-dkms|-open)?$|nvidia-driver-\d+$")
ADI = re.compile(r"[A-Za-z0-9_][A-Za-z0-9._+:-]*")
_yon = None


def os_bilgi():
    d = {}
    for y in ("/etc/os-release", "/usr/lib/os-release"):
        try:
            for s in Path(y).read_text(errors="replace").splitlines():
                if "=" in s:
                    k, v = s.split("=", 1)
                    d.setdefault(k, v.strip().strip('"\''))
        except OSError:
            pass
    return d


def yon():
    """Kullanılan paket yöneticisi. Önce sistemin kendi adına bakılır: birinde ötekinin aracı da kurulu olabilir."""
    global _yon
    if _yon is None:
        o = os_bilgi()
        kim = f'{o.get("ID", "")} {o.get("ID_LIKE", "")}'.lower().split()
        sira = [y for y, l in AILE.items() if any(k.startswith(a) for k in kim for a in l)] + list(AD)
        _yon = next((y for y in sira if shutil.which(AD[y])), "")
        if Path("/run/ostree-booted").exists():
            _yon = "ostree"  # Silverblue, Kinoite: sistem kendi aracıyla bütün olarak güncellenir
    return _yon


def ad(p):
    return ESLES.get(p, {}).get(yon(), p)


def kur_yaz(p):
    """Kullanıcının Uçbirim'e yazacağı komut; yönetici tanınmıyorsa boş."""
    p = ad(p)
    return {"dnf": f"sudo dnf install {p}", "apt": f"sudo apt install {p}", "pacman": f"sudo pacman -S {p}",
            "zypper": f"sudo zypper install {p}", "ostree": f"rpm-ostree install {p}"}.get(yon(), "")


# ------------------------------------------------------------------ güncelleme
def _dnf():
    k, c, _ = calistir("dnf", "-q", "repoquery", "--refresh", "--upgrades", "--latest-limit=1",
                       "--qf", "%{name}|%{evr}|%{arch}|%{downloadsize}|%{summary}\n", sure=240)
    s, gor = [], set()
    for x in c.splitlines():
        p = x.split("|", 4)
        if len(p) == 5 and (p[0], p[2]) not in gor:
            gor.add((p[0], p[2]))
            s.append((p[0], p[1], p[4], int(p[3]) if p[3].isdigit() else 0))
    return s, "Paket listesi alınamadı, internet bağlantına bak." if k else ""


def _apt():
    n = ""
    if shutil.which("pkcon"):  # listeyi parolasız tazeleyebilen tek yol
        calistir("pkcon", "refresh", "-p", sure=180)
    try:
        t = max((q.stat().st_mtime for q in Path("/var/lib/apt/lists").glob("*Release")), default=0)
        if time.time() - t > 2 * 86400:
            n = "Paket listesi eski. “Hepsini güncelle” listeyi önce tazeler, bu yüzden daha çok güncelleme çıkabilir."
    except OSError:
        pass
    k, c, _ = calistir("apt", "list", "--upgradable", sure=60)
    l = re.findall(r"^([^/\s]+)/\S+ (\S+) \S+ \[", c, re.M)
    ac = {}
    if l:
        _, d, _ = calistir("dpkg-query", "-W", "-f", "${Package}|${binary:Summary}\\n", *[a for a, _ in l], sure=30)
        ac = dict(x.split("|", 1) for x in d.splitlines() if "|" in x)
    return [(a, v, ac.get(a, ""), 0) for a, v in l], "Paket listesi okunamadı." if k else n


def _pacman():
    if shutil.which("checkupdates"):
        k, c, _ = calistir("checkupdates", "--nocolor", sure=180)
        h = "" if k in (0, 2) else "Paket listesi alınamadı, internet bağlantına bak."
    else:
        k, c, _ = calistir("pacman", "-Qu", sure=60)
        h = "Liste son eşitlemeden. Güncel görmek için pacman-contrib paketi gerekir."
    return [(a, v, "", 0) for a, v in re.findall(r"^(\S+) \S+ -> (\S+)$", c, re.M)], h


def _zypper():
    dup = "tumbleweed" in os_bilgi().get("ID", "") or "slowroll" in os_bilgi().get("ID", "")
    k, c, _ = calistir("zypper", "--non-interactive", "--xmlout", "list-updates", *(["--all"] if dup else []), sure=240)
    s = []
    try:
        for u in ET.fromstring(c[c.index("<?xml") if "<?xml" in c else 0:]).iter("update"):
            if u.get("name") and u.get("kind", "package") == "package":
                s.append((u.get("name"), u.get("edition", ""), (u.findtext("summary") or "").strip(), 0))
    except (ET.ParseError, ValueError):
        return [], "Paket listesi alınamadı, internet bağlantına bak."
    return s, ""


def bekleyen():
    """([{ad, surum, aciklama, boy, yeniden}], not ya da hata)"""
    y = yon()
    if y == "ostree":
        return [], "Bu Linux bütün olarak güncelleniyor. Sistem için Uçbirim’e “rpm-ostree upgrade” yaz."
    f = {"dnf": _dnf, "apt": _apt, "pacman": _pacman, "zypper": _zypper}.get(y)
    if not f:
        return [], ""
    l, h = f()
    return [{"ad": a, "surum": v, "aciklama": c, "boy": b, "yeniden": bool(YENIDEN.match(a))} for a, v, c, b in l], h


def tek_olur():
    """Arch'ta tek paketi güncellemek sistemi bozabilir, Tumbleweed de bütün olarak güncellenir."""
    return yon() in ("dnf", "apt") or yon() == "zypper" and "leap" in os_bilgi().get("ID", "")


def guncelle_komut(l=None):
    """Kök yetkisiyle çalışacak güncelleme satırı. l: yalnız bu paketler."""
    y, p = yon(), " ".join(map(shlex.quote, l or [])) if tek_olur() else ""
    if y == "dnf":
        return "dnf -y --refresh upgrade " + p  # --refresh: kök kendi eski listesiyle "yapılacak bir şey yok" demesin
    if y == "apt":
        s = "apt-get -y -o DPkg::Lock::Timeout=120 -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold "
        return "export DEBIAN_FRONTEND=noninteractive; apt-get update; " + s + (
            f"install --only-upgrade {p}" if p else "upgrade --with-new-pkgs")
    if y == "pacman":
        return "pacman -Syu --noconfirm"
    if y == "zypper":
        return "zypper --non-interactive refresh; zypper --non-interactive " + (
            f"update {p}" if tek_olur() else "dist-upgrade")
    return ""


def kurulu_komut():
    """Kurulu paketleri sürümleriyle yazan komut: güncelleme gerçekten bir şey değiştirdi mi diye bakılır."""
    return {"dnf": "rpm -qa", "zypper": "rpm -qa", "apt": "dpkg-query -W", "pacman": "pacman -Q"}.get(yon(), "true")


# ------------------------------------------------------------------ program kaldırma
def kimin(yol):
    """Dosyayı kuran paketin adı, yoksa boş."""
    y = yon()
    if y in ("dnf", "zypper", "ostree"):
        k, c, _ = calistir("rpm", "-qf", "--qf", "%{NAME}\n", str(yol))
    elif y == "apt":
        k, c, _ = calistir("dpkg", "-S", str(yol))
        c = "\n".join(s.split(":")[0].split(",")[0] for s in c.splitlines() if not s.startswith("diversion"))
    elif y == "pacman":
        k, c, _ = calistir("pacman", "-Qqo", str(yol))
    else:
        return ""
    return c.strip().splitlines()[0].strip() if not k and c.strip() else ""


def gerekenler(p):
    """Bu paket kaldırılsa onunla birlikte gidecek öteki paketler. Yalnız dener, bir şey silmez."""
    y = yon()
    if y in ("dnf", "zypper"):
        _, c, h = calistir("rpm", "-e", "--test", p, sure=20)
        return sorted(set(re.findall(r"is needed by \(installed\) (\S+)", h + c)))
    if y == "apt":
        k, c, h = calistir("apt-get", "-s", "remove", p, sure=30)
        return sorted(set(re.findall(r"^Remv (\S+)", c, re.M)) - {p})
    _, c, h = calistir("pacman", "-Rp", p, sure=20)
    return sorted(set(re.findall(r"required by (\S+)", h + c)))


def kaldir_komut(p):
    return {"dnf": ["dnf", "-y", "remove", "--no-autoremove", p], "apt": ["apt-get", "-y", "remove", p],
            "pacman": ["pacman", "-R", "--noconfirm", p],
            "zypper": ["zypper", "--non-interactive", "remove", p]}.get(yon())
