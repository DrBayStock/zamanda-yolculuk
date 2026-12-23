# Lisans: GPL-3.0 (LICENSE dosyasına bak)
"""0.9 ile gelenler: ağ (uçak modu, VPN, paylaşma), tarih, fare, varsayılan programlar,
program kaldırma, ekran görüntüsü ve videosu, ses çevirme, döviz kurları, radyo listesi."""
import base64
import json
import os
import re
import shlex
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

import paket
import programlar
import sistem
from sistem import BURASI, ORTAM, calistir, eksik, oku, sakla

KIMLIK = re.compile(r"[A-Za-z0-9_][A-Za-z0-9._+-]*")


def son(h, yoksa):
    return ((h or "").strip().splitlines() or [yoksa])[-1][:300]


# ------------------------------------------------------------------ ağ
HOT = "Zamanda Paylaşım"


def ucak_oku():
    l = [Path(p) for p in Path("/sys/class/rfkill").glob("*")]
    d = [(p / "soft").read_text().strip() == "1" for p in l
         if (p / "type").read_text().strip() in ("wlan", "bluetooth", "wwan")]
    return bool(d) and all(d)


def ag(_=None):
    k, c, h = calistir("nmcli", "-t", "-f", "UUID,TYPE,ACTIVE,NAME", "connection", "show")
    if k:
        return {"hata": eksik("NetworkManager") if k == 127 else "Ağ bilgisi okunamadı."}
    vpn, hot = [], None
    for s in c.splitlines():
        p = sistem.alanlar(s)
        if len(p) < 4:
            continue
        if p[1] in ("vpn", "wireguard"):
            vpn.append({"ad": p[3], "kim": p[0], "acik": p[2] == "yes"})
        elif p[3] == HOT and p[2] == "yes":
            _, x, _ = calistir("nmcli", "-s", "-g", "802-11-wireless.ssid,802-11-wireless-security.psk",
                               "connection", "show", p[0])
            y = x.splitlines() + ["", ""]
            hot = {"ad": y[0], "sifre": y[1]}
    try:
        u = ucak_oku()
    except OSError:
        u = False
    return {"ucak": u, "vpn": sorted(vpn, key=lambda q: q["ad"].casefold()), "hot": hot}


def ucak(v):
    k, c, h = calistir("rfkill", "block" if v else "unblock", "all")
    k2, _, h2 = calistir("nmcli", "radio", "all", "off" if v else "on")
    return son(h or h2, "Uçak modu değiştirilemedi.") if k and k2 else ""


def vpn(a):
    kim = next((q["kim"] for q in ag().get("vpn", []) if q["ad"] == a["ad"]), None)
    if not kim:
        return "VPN bulunamadı."
    k, c, h = calistir("nmcli", "connection", "up" if a["ac"] else "down", "uuid", kim, sure=45)
    if not k:
        return ""
    if re.search(r"secrets|password|agent", h, re.I):
        return "Bu VPN parola istiyor. Uçbirim’de şunu yaz:\nnmcli --ask connection up " + shlex.quote(a["ad"])
    return son(h, "VPN’e bağlanılamadı.")


def vpn_ekle(a):
    m = str(a["metin"])
    wg = bool(re.search(r"^\s*\[Interface\]", m, re.M | re.I))
    if not wg and not re.search(r"^\s*(remote|client|dev)\b", m, re.M):
        return "Bu bir VPN dosyası değil."
    ad = re.sub(r"[^A-Za-z0-9_-]", "", Path(str(a["ad"])).stem)[:15] or "vpn"
    with tempfile.TemporaryDirectory() as d:  # yalnız kendi kullanıcın okuyabilir
        y = Path(d) / f"{ad}.{'conf' if wg else 'ovpn'}"
        y.write_text(m, encoding="utf-8")
        k, c, h = calistir("nmcli", "connection", "import", "type", "wireguard" if wg else "openvpn",
                           "file", str(y), sure=15)
    if k:
        return eksik("NetworkManager-openvpn") if "plugin" in h.lower() or "unknown VPN" in h else \
            son(h, "VPN eklenemedi.")
    u = re.search(r"\(([0-9a-f-]{36})\)", c)
    if u:
        calistir("nmcli", "connection", "modify", u[1], "connection.autoconnect", "no")
    return ""


def paylas(a):
    if not a:
        k, _, h = calistir("nmcli", "connection", "down", "id", HOT, sure=15)
        return son(h, "Durdurulamadı.") if k else ""
    ad, si = str(a["ad"])[:32] or "Zamanda Yolculuk", str(a["sifre"])
    if not 8 <= len(si) <= 63:
        return "Şifre 8 ile 63 harf arasında olmalı."
    calistir("nmcli", "connection", "delete", "id", HOT)
    k, c, h = calistir("nmcli", "device", "wifi", "hotspot", "con-name", HOT, "ssid", ad,
                       "password", si, sure=30)
    return son(h, "Paylaşma başlatılamadı, Wi-Fi kartın desteklemiyor olabilir.") if k else ""


# ------------------------------------------------------------------ tarih
def tarih(_=None):
    k, c, h = calistir("timedatectl", "show")
    if k:
        return {"hata": "Saat ayarları okunamadı."}
    d = dict(s.split("=", 1) for s in c.splitlines() if "=" in s)
    l = calistir("timedatectl", "list-timezones")[1].split()
    return {"dilim": d.get("Timezone", "UTC"), "ntp": d.get("NTP") == "yes", "l": l or [d.get("Timezone", "UTC")]}


def tarih_yap(a):
    t, v = a["k"], a["v"]
    if t == "dilim":
        if v not in tarih().get("l", []):
            return "Bilinmeyen saat dilimi."
        kom = ("set-timezone", v)
    elif t == "ntp":
        kom = ("set-ntp", "true" if v else "false")
    elif t == "saat" and re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d(:\d\d)?", str(v)):
        kom = ("set-time", v)
    else:
        return "Geçersiz ayar."
    k, c, h = calistir("timedatectl", *kom, sure=120)
    return ("Parola girilmedi, değişmedi." if re.search("authent|denied|authoriz", h, re.I)
            else son(h, "Değiştirilemedi.")) if k else ""


# ------------------------------------------------------------------ fare, pencereler (kendi oturumumuz)
FARE = {"hiz": 0, "ivme": True, "solak": False, "ters": False, "dhiz": 0, "dtik": True,
        "ddogal": False, "yasla": True, "masa": 1, "cift": 500}
CIFT = (350, 500, 800)  # iki tık arasında geçebilecek süre, binde bir saniye


def cift_sure(a):
    q = a.get("cift") if isinstance(a, dict) else None
    return q if q in CIFT else 500


def fare(_=None):
    return FARE | (oku("fare.json") or {})


def fare_yaz(a):
    y = {}
    for k, v in FARE.items():
        q = a.get(k, v)
        y[k] = cift_sure(a) if k == "cift" else bool(q) if isinstance(v, bool) else max(1, min(4, int(q))) if k == "masa" else max(-10, min(10, int(q)))
    sakla("fare.json", y)
    sistem.labwc_yaz()
    return "Kaydedildi, oturumu kapatıp açınca geçerli olur." if calistir("labwc", "--reconfigure")[0] else ""


# ------------------------------------------------------------------ varsayılan programlar
TURLER = [("web", "İnternet", ["x-scheme-handler/https", "x-scheme-handler/http", "text/html"]),
          ("posta", "E-posta", ["x-scheme-handler/mailto"]),
          ("muzik", "Müzik", ["audio/mpeg", "audio/flac", "audio/ogg", "audio/x-wav", "audio/mp4"]),
          ("video", "Video", ["video/mp4", "video/x-matroska", "video/webm", "video/x-msvideo"]),
          ("resim", "Resim", ["image/png", "image/jpeg", "image/webp", "image/gif"]),
          ("pdf", "PDF", ["application/pdf"]),
          ("metin", "Metin", ["text/plain"]),
          ("arsiv", "Sıkıştırılmış dosya", ["application/zip", "application/x-7z-compressed",
                                            "application/x-compressed-tar"])]


def mime(t):
    k, c, h = calistir("gio", "mime", t)
    l = re.findall(r"^\s+(\S.*)\.desktop\s*$", c, re.M)
    v = re.search(r"^Default application.*: (.+)\.desktop\s*$", c, re.M)
    return (v[1] if v else ""), list(dict.fromkeys(l))


def varsayilan(_=None):
    if not shutil.which("gio"):
        return {"hata": eksik("glib2")}
    p, s = programlar.tara(), []
    for k, ad, t in TURLER:
        v, l = mime(t[0])
        s.append({"k": k, "ad": ad, "v": v if v in p else "",
                  "l": sorted([[i, p[i]["ad"]] for i in l if i in p], key=lambda q: q[1].casefold())})
    return {"l": s}


def varsayilan_yap(a):
    t = next((t for k, _, t in TURLER if k == a["k"]), None)
    if not t or a["p"] not in mime(t[0])[1]:
        return "Bu program bu iş için uygun değil."
    for i, m in enumerate(t):
        if i and a["p"] not in mime(m)[1]:
            continue
        k, c, h = calistir("gio", "mime", m, a["p"] + ".desktop")
        if k:
            return son(h, "Değiştirilemedi.")
    return ""


# ------------------------------------------------------------------ program kaldırma
KORU = re.compile(r"(plasma|kde|kf6|kwin|sddm|dolphin|konsole|systemsettings|discover|polkit|fedora|"
                  r"dnf|rpm|apt|dpkg|pacman|zypper|flatpak|ubuntu|mint|linux|systemd|cinnamon|xfce4|mate-|gnome-session|gnome-shell|labwc|sway|python3|NetworkManager|firewall|"
                  r"selinux|setroubleshoot|xorg|wayland)", re.I)


def kaldir_bul(kimlik):
    """(tür, ad, ek, hata)"""
    p = programlar.tara().get(str(kimlik))
    if not p:
        return None, "", "", "Program bulunamadı."
    y = Path(p["yol"])
    if "/flatpak/exports/" in str(y):
        if not KIMLIK.fullmatch(kimlik):
            return None, "", "", "Geçersiz program adı."
        return "flatpak", kimlik, "--user" if y.is_relative_to(Path.home()) else "--system", ""
    if y.is_relative_to(Path.home()):
        return None, "", "", "Bu program paketle kurulmamış (Wine, Steam ya da elle eklenmiş olabilir). " \
                             "Kendi kaldırıcısıyla kaldırman gerekir."
    ad = paket.kimin(y)
    if not KIMLIK.fullmatch(ad):
        return None, "", "", "Bu programın hangi paketle geldiği bulunamadı."
    if KORU.match(ad):
        return None, "", "", f"“{ad}” sistemin parçası, buradan kaldırılamaz."
    if not paket.kaldir_komut(ad):
        return None, "", "", "Bu Linux’ta program kaldırmayı bilmiyorum, onun kendi aracını kullan."
    g = paket.gerekenler(ad)
    if g:
        return None, "", "", "Başka programlar buna ihtiyaç duyuyor, kaldırılamaz:\n" + ", ".join(g[:6]) + \
            (f" ve {len(g) - 6} tane daha" if len(g) > 6 else "")
    return "dnf", ad, "", ""


def kaldir_bak(kimlik):
    t, ad, _, h = kaldir_bul(kimlik)
    return {"hata": h} if h else {"aciklama": f"{'Flatpak' if t == 'flatpak' else 'Paket'}: {ad}"}


def kaldir(kimlik):
    t, ad, ek, h = kaldir_bul(kimlik)
    if h:
        return h
    if t == "flatpak":
        k, c, h = calistir("flatpak", "uninstall", "-y", "--noninteractive", ek, ad, sure=300)
    else:
        k, c, h = calistir("systemd-run", "--unit=zamanda-kaldirma", "--collect", "--quiet", "--wait", "--pipe",
                           *paket.kaldir_komut(ad), sure=600)
    if k:
        return "Parola girilmedi, kaldırılmadı." if re.search("authent|authoriz|dismiss|denied", h, re.I) \
            else son(h or c, "Kaldırılamadı.")
    return ""


# ------------------------------------------------------------------ ekran görüntüsü ve videosu
def ekran_cek(t):
    if not shutil.which("grim"):
        return eksik("grim")
    if t == "alan" and not shutil.which("slurp"):
        return eksik("slurp")
    c = subprocess.run(["bash", str(BURASI / "oturum/ekran-goruntusu.sh"), t if t == "alan" else "tam"],
                       env=ORTAM, capture_output=True, text=True, timeout=300)
    return c.stdout.strip()


def ekran_video(a):
    b = str(BURASI / "oturum/ekran-video.sh")
    if a.get("bak"):
        return subprocess.run(["bash", b, "bak"], env=ORTAM).returncode == 0
    if a.get("dur"):
        return subprocess.run(["bash", b, "dur"], env=ORTAM, capture_output=True, text=True).stdout.strip()
    if not shutil.which("wf-recorder"):
        return eksik("wf-recorder")
    if a.get("alan") and not shutil.which("slurp"):
        return eksik("slurp")
    # çıktı dosyaya gider: kayıt sürerken boru açık kalıp isteği kilitlemesin
    with tempfile.TemporaryFile("w+") as f:
        subprocess.run(["bash", b, "alan" if a.get("alan") else "tam", "ses" if a.get("ses") else ""],
                       env=ORTAM, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.DEVNULL, timeout=300)
        f.seek(0)
        return f.read().strip()


# ------------------------------------------------------------------ ses çevirme
def ses_cevir(a):
    kod = {"mp3": ["-c:a", "libmp3lame", "-q:a", "2"], "ogg": ["-c:a", "libvorbis", "-q:a", "5"]}.get(a["tur"])
    if not kod:
        return {"hata": "Bilinmeyen biçim."}
    if not shutil.which("ffmpeg"):
        return {"hata": eksik("ffmpeg-free") + "\nWAV olarak kaydedebilirsin."}
    with tempfile.TemporaryDirectory() as d:
        g, c = Path(d) / "g.wav", Path(d) / ("c." + a["tur"])
        g.write_bytes(base64.b64decode(a["veri"]))
        k, _, h = calistir("ffmpeg", "-v", "error", "-y", "-i", str(g), *kod, str(c), sure=300)
        if k:
            return {"hata": son(h, "Çevrilemedi.")}
        return {"veri": base64.b64encode(c.read_bytes()).decode()}


# ------------------------------------------------------------------ internet: kurlar ve radyolar
def indir(u, sinir=4_000_000):
    q = urllib.request.Request(u, headers={"User-Agent": "ZamandaYolculuk/0.9"})
    with urllib.request.urlopen(q, timeout=10) as c:
        return c.read(sinir)


def kurlar(_=None):
    try:
        x = ET.fromstring(indir("https://www.tcmb.gov.tr/kurlar/today.xml"))
        o = {"TRY": 1}
        for c in x.findall("Currency"):
            v, b = c.findtext("ForexSelling") or c.findtext("ForexBuying"), c.findtext("Unit") or "1"
            if v and c.get("Kod"):
                o[c.get("Kod")] = float(v) / float(b)
        if len(o) < 2:
            raise ValueError
        return {"t": x.get("Tarih", ""), "o": o}
    except (OSError, ValueError, ET.ParseError, urllib.error.URLError):
        return {"hata": "Kurlar alınamadı, internet bağlantına bak."}


def radyo(q):
    a = {"limit": 60, "hidebroken": "true", "order": "clickcount", "reverse": "true"}
    a |= {"name": str(q)[:60]} if q else {"countrycode": "TR"}
    for s in ("de1", "de2", "fi1", "all"):
        try:
            j = json.loads(indir(f"https://{s}.api.radio-browser.info/json/stations/search?" + urllib.parse.urlencode(a)))
        except (OSError, ValueError, urllib.error.URLError):
            continue
        l, g = [], set()
        for x in j:
            u, ad = x.get("url_resolved") or "", (x.get("name") or "").strip()[:80]
            if re.match(r"https?://\S+$", u) and not x.get("hls") and ad and u not in g:
                g.add(u)
                l.append({"ad": ad, "src": u, "ulke": (x.get("country") or ""),
                          "etiket": ", ".join((x.get("tags") or "").split(",")[:3]), "kbps": x.get("bitrate") or 0})
        return {"l": l[:50]}
    return {"hata": "Radyo listesi alınamadı, internet bağlantına bak."}


def gecici_resim(v):
    y = sistem.VERI / "cizim-arkaplan.png"
    y.parent.mkdir(parents=True, exist_ok=True)
    y.write_bytes(base64.b64decode(v))
    return str(y)


SOZLUK = ("ag", "tarih", "varsayilan", "kaldir_bak", "ses_cevir", "kurlar", "radyo", "fare")
OTURUM_ISLER = {"fare": fare, "fare_yaz": fare_yaz, "ekran_cek": ekran_cek, "ekran_video": ekran_video}
ISLER = {"ag": ag, "ucak": ucak, "vpn": vpn, "vpn_ekle": vpn_ekle, "paylas": paylas, "tarih": tarih,
         "tarih_yap": tarih_yap, "varsayilan": varsayilan, "varsayilan_yap": varsayilan_yap,
         "kaldir_bak": kaldir_bak, "kaldir": kaldir, "ses_cevir": ses_cevir, "kurlar": kurlar,
         "radyo": radyo, "gecici_resim": gecici_resim}
