# Lisans: GPL-3.0 (LICENSE dosyasına bak)
"""Güncellemeler: sistem paketleri (paket.py) ve Flatpak.

Bakmak yetki istemez. Kurulum, sistemin kendi parola penceresiyle ayrı bir sistem
hizmetinde çalışır: bu program kapansa bile yarıda kesilmez.
"""
import os
import re
import shlex
import shutil
import time
from pathlib import Path

import paket
from sistem import VERI, calistir

BIRIM = "zamanda-guncelleme"
KAYIT = Path("/run/zamanda-guncelleme.log")
FKAYIT = VERI / "flatpak.log"
BITTI = "ZAMANDA-BITTI"
AYNI = "ZAMANDA-AYNI"  # komut hatasız bitti ama hiçbir paket değişmedi


def bak(_=None):
    """Bekleyen güncellemeler. İlk bakışta paket listeleri indiği için uzun sürebilir."""
    s, hata = [], []
    l, h = paket.bekleyen()
    s += [{"tur": "dnf"} | q for q in l]  # "dnf": arayüzde sistem paketleri, hangi yönetici olursa olsun
    if h:
        hata.append(h)
    if shutil.which("flatpak"):
        k, c, h = calistir("flatpak", "remote-ls", "--updates", "--columns=name,application,version",
                           sure=120)
        if k:
            hata.append("Flatpak listesi alınamadı.")
        for x in c.splitlines():
            p = x.split("\t")
            if len(p) >= 2 and "." in p[1]:
                s.append({"tur": "flatpak", "ad": p[0] or p[1], "kim": p[1], "aciklama": p[1],
                          "surum": p[2] if len(p) > 2 else "", "boy": 0, "yeniden": False})
    if not paket.yon() and not shutil.which("flatpak"):
        hata.append("Bu Linux’un paket yöneticisini tanımıyorum, güncellemeyi onun kendi aracından yap.")
    s.sort(key=lambda q: (q["tur"] != "dnf", not q["yeniden"], q["ad"].casefold()))
    return {"l": s, "hata": " ".join(hata), "zaman": time.time(), "tek": paket.tek_olur()}


def kayit_oku(y, calisiyor):
    try:
        with open(y, "rb") as f:
            f.seek(max(0, os.fstat(f.fileno()).st_size - 200_000))
            t = f.read().decode(errors="replace")
    except OSError:
        return {"calisiyor": calisiyor, "satir": "", "yuzde": 0, "kod": None}
    m = re.search(BITTI + r" (\d+)", t)
    l = [re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", x).strip()
         for x in t.replace("\r", "\n").splitlines() if x.strip()]
    l = [x for x in l if not x.startswith((BITTI, AYNI))]
    a = re.findall(r"[\[(]\s*(\d+)/(\d+)[\])]", "\n".join(l[-60:]))
    y = 0
    if a and int(a[-1][1]):
        y = min(99, round(int(a[-1][0]) / int(a[-1][1]) * 100))
    return {"calisiyor": calisiyor and not m, "satir": l[-1][:160] if l else "",
            "yuzde": 100 if m else y, "kod": int(m[1]) if m else None, "son": l[-400:], "ayni": AYNI in t}


def etkin(*tur):
    return calistir("systemctl", *tur, "is-active", BIRIM + ".service")[1].strip() in (
        "active", "activating", "reloading", "deactivating")


def durum(_=None):
    d = kayit_oku(KAYIT, etkin())
    f = kayit_oku(FKAYIT, etkin("--user"))
    return {"dnf": d, "flatpak": f}


def kur(a):
    """a: {"dnf": true ya da [paket adları], "flatpak": true ya da [kimlikler]}"""
    sec, pk = {}, None
    for t in ("dnf", "flatpak"):
        v = a.get(t)
        if isinstance(v, list):
            if not all(re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9._+:-]*", str(x)) for x in v):
                return "Geçersiz paket adı."
            sec[t] = "".join(" " + shlex.quote(x) for x in v)
            if t == "dnf":
                pk = v
        else:
            sec[t] = ""
    if a.get("dnf"):
        if not paket.guncelle_komut():
            return "Bu Linux’un paket yöneticisini tanımıyorum."
        if etkin():
            return "Güncelleme zaten sürüyor."
        # kapatma ve uyku, kurulum bitene kadar bekletilir
        ozet = "$(" + paket.kurulu_komut() + " | sort | cksum)"
        kom = ('o="' + ozet + '"; systemd-inhibit --what=shutdown:sleep --who="Zamanda Yolculuk" '
               '--why="Güncellemeler kuruluyor" /bin/sh -c ' + shlex.quote(paket.guncelle_komut(pk))
               + '; k=$?; [ "$o" = "' + ozet + '" ] && echo "' + AYNI + '"; echo "' + BITTI + ' $k"')
        k, c, h = calistir("systemd-run", f"--unit={BIRIM}", "--collect", "--quiet",
                           "-p", f"StandardOutput=truncate:{KAYIT}", "-p", "StandardError=inherit",
                           "-p", "Description=Sistem guncellemesi", "/bin/sh", "-c", kom, sure=180)
        if k:
            h = (h or c).strip()
            return "Parola girilmedi, güncelleme başlamadı." if re.search(
                "authenti|denied|authoriz|dismiss", h, re.I) else "Güncelleme başlatılamadı. " + h[-200:]
    if a.get("flatpak") and not etkin("--user"):
        VERI.mkdir(parents=True, exist_ok=True)
        kom = 'flatpak update -y --noninteractive' + sec["flatpak"] + '; echo "' + BITTI + ' $?"'
        k, c, h = calistir("systemd-run", "--user", f"--unit={BIRIM}", "--collect", "--quiet",
                           "-p", f"StandardOutput=truncate:{FKAYIT}", "-p", "StandardError=inherit",
                           "/bin/sh", "-c", kom, sure=20)
        if k:
            return "Flatpak güncellemesi başlatılamadı. " + (h or c).strip()[-200:]
    return ""


ISLER = {"gun_bak": bak, "gun_kur": kur, "gun_durum": durum}
