# Lisans: GPL-3.0 (LICENSE dosyasına bak)
"""Günlük işler (1.0): mikrofon, Bluetooth eşleştirme, gizli Wi-Fi, birlikte aç, bilgisayarda arama, makro ve ekran klavyesi tuşları."""
import json
import os
import re
import shutil
import subprocess
import time
import unicodedata
import zipfile
from pathlib import Path

import programlar
import sistem
from sistem import ORTAM, calistir, eksik, oku, sakla

MIK = "@DEFAULT_AUDIO_SOURCE@"
MAC = re.compile(r"[0-9A-F]{2}(:[0-9A-F]{2}){5}")


def son(h, yoksa):
    return ((h or "").strip().splitlines() or [yoksa])[-1][:300]


# ------------------------------------------------------------------ mikrofon
def mikrofon(_=None):
    k, c, _h = calistir("pactl", "-f", "json", "list", "sources")
    sec = calistir("pactl", "get-default-source")[1].strip()
    try:
        l = [{"id": s["name"], "ad": sistem.ses_adi(s), "secili": s["name"] == sec}
             for s in json.loads(c) if not s["name"].endswith(".monitor")] if not k else []
    except (ValueError, KeyError):
        l = []
    k, c, _h = calistir("wpctl", "get-volume", MIK)
    m = re.search(r"([\d.]+)", c)
    return {"l": l, "hacim": round(float(m[1]) * 100) if m and not k else None, "sessiz": "MUTED" in c}


def mik_yap(a):
    if "id" in a:
        if a["id"] not in [q["id"] for q in mikrofon()["l"]]:
            return "Mikrofon bulunamadı."
        k, _, h = calistir("pactl", "set-default-source", a["id"])
    else:
        calistir("wpctl", "set-mute", MIK, "1" if a.get("sessiz") else "0")
        k, _, h = calistir("wpctl", "set-volume", MIK, f"{max(0, min(100, int(a['hacim']))) / 100:.2f}")
    return son(h, "Değiştirilemedi.") if k else ""


# ------------------------------------------------------------------ bluetooth
def _cihaz(*a):
    return dict(re.findall(r"^Device ([0-9A-F:]{17}) (.+)$", calistir("bluetoothctl", *a)[1], re.M))


def bt_ara(_=None):
    """10 saniye arar; adı olmayan (yalnız adresi görünen) cihazlar gösterilmez."""
    calistir("bluetoothctl", "--timeout", "10", "scan", "on", sure=16)
    es, l = _cihaz("devices", "Paired"), []
    for m, ad in _cihaz("devices").items():
        if m in es or re.fullmatch(r"[0-9A-F]{2}(-[0-9A-F]{2}){5}", ad):
            continue
        t = re.search(r"Icon: (\S+)", calistir("bluetoothctl", "info", m)[1])
        l.append({"mac": m, "ad": ad, "tur": t[1] if t else ""})
    return {"l": sorted(l, key=lambda q: (not q["tur"], q["ad"].casefold()))}


def bt_esle(m):
    if not MAC.fullmatch(str(m)):
        return "Bilinmeyen cihaz."
    k, c, h = calistir("bluetoothctl", "--agent", "NoInputNoOutput", "pair", m, sure=40)
    if m not in _cihaz("devices", "Paired"):
        t = c + h
        if re.search(r"Authentication|Rejected|passkey|PIN", t, re.I):
            return "Bu cihaz kod istiyor. Klavye ya da telefonsa sistemin kendi Bluetooth penceresinden eşleştir."
        return "Eşleştirilemedi. Cihazın eşleştirme modunda (ışığı yanıp söner) ve yakında olduğundan emin ol."
    calistir("bluetoothctl", "trust", m)
    k, c, _h = calistir("bluetoothctl", "connect", m, sure=25)
    return "Eşleştirildi ama bağlanılamadı. Listeden Bağlan’a bas." if k or "Failed" in c else ""


def bt_unut(m):
    if not MAC.fullmatch(str(m)):
        return "Bilinmeyen cihaz."
    k, c, h = calistir("bluetoothctl", "remove", m, sure=10)
    return son(h or c, "Unutulamadı.") if k else ""


# ------------------------------------------------------------------ wi-fi
def wifi_gizli(a):
    ad, si = str(a["ad"]), str(a.get("sifre") or "")
    if not ad or ad.startswith("-") or len(ad.encode()) > 32:
        return "Ağ adı geçersiz."
    k, c, h = calistir("nmcli", *(["--ask"] if si else []), "device", "wifi", "connect", ad, "hidden", "yes",
                       sure=50, girdi=si + "\n" if si else None)
    if not k:
        return ""
    if re.search(r"[Ss]ecrets|password|wireless-security", h + c):
        return "Şifre yanlış olabilir."
    return "Bu adda bir ağ bulunamadı. Adını büyük küçük harfine kadar aynı yaz." \
        if "No network" in h + c else son(h or c, "Bağlanılamadı.")


def wifi_unut(ad):
    for s in calistir("nmcli", "-t", "-f", "UUID,TYPE,NAME", "connection", "show")[1].splitlines():
        p = sistem.alanlar(s)
        if len(p) == 3 and p[1] == "802-11-wireless" and p[2] == ad:
            k, c, h = calistir("nmcli", "connection", "delete", "uuid", p[0], sure=15)
            return son(h, "Unutulamadı.") if k else ""
    return "Bu ağ kayıtlı değil."


# ------------------------------------------------------------------ birlikte aç
def birlikte(yol):
    y = Path(str(yol))
    if not y.is_file():
        return {"hata": "Dosya bulunamadı."}
    m = re.search(r"standard::content-type: (\S+)", calistir("gio", "info", "-a", "standard::content-type", str(y))[1])
    p, t = programlar.tara(), m[1] if m else ""
    from yeni import mime
    v, l = mime(t) if t else ("", [])
    b = {i: programlar.oku(q["yol"]) or {} for i, q in p.items()}
    uy = [i for i in l if i in p]
    # yalnız dosya alabilen programlar (Exec satırında %f, %u ... olanlar)
    ot = [i for i in p if i not in uy and re.search(r"%[fFuU]", b[i].get("Exec", ""))]
    a = lambda i: {"id": i, "ad": p[i]["ad"]}
    return {"tur": t, "v": v, "uygun": [a(i) for i in uy],
            "oteki": sorted((a(i) for i in ot), key=lambda q: q["ad"].casefold())}


def birlikte_hep(a):
    """Bu dosya türünü hep bu programla aç."""
    if not re.fullmatch(r"[\w.+-]+/[\w.+-]+", str(a["tur"])) or a["id"] not in programlar.tara():
        return "Geçersiz seçim."
    k, _, h = calistir("gio", "mime", a["tur"], a["id"] + ".desktop")
    return son(h, "Ayarlanamadı.") if k else ""


# ------------------------------------------------------------------ bilgisayarda arama
METIN = {".txt", ".md", ".csv", ".log", ".html", ".htm", ".json", ".xml", ".ini", ".conf", ".py", ".js", ".sh",
         ".css", ".c", ".h", ".java", ".kt", ".tex", ".srt"}
ATLA = {"node_modules", "__pycache__", ".git", ".cache", ".Trash-1000", "lost+found"}


def _icinde(y, q):
    try:
        if y.stat().st_size > 5_000_000:
            return False
        if y.suffix.lower() == ".docx":
            with zipfile.ZipFile(y) as z:
                if z.getinfo("word/document.xml").file_size > 40_000_000:
                    return False
                t = re.sub(r"<[^>]+>", "", re.sub(r"</w:p>", "\n", z.read("word/document.xml").decode("utf-8", "replace")))
        elif y.suffix.lower() in METIN:
            t = y.read_text(encoding="utf-8", errors="replace")
        else:
            return False
        return q in sade(t)
    except (OSError, KeyError, zipfile.BadZipFile, ValueError):
        return False


def sade(s):
    """Büyük küçük harf ve Türkçe işaret farkı aranmaz: "Ödev" ile "odev" aynıdır."""
    s = unicodedata.normalize("NFD", s.lower())
    return "".join(c for c in s if not "\u0300" <= c <= "\u036f").replace("ı", "i")


def genel_ara(a):
    q, ic = sade(str(a["q"]).strip()), bool(a.get("ic"))
    if len(q) < 2:
        return {"hata": "En az 2 harf yaz."}
    kok = [Path.home()]
    if a.get("disk"):
        kok += [d for u in (Path("/run/media") / os.environ.get("USER", "-"), Path("/mnt")) if u.is_dir()
                for d in u.iterdir() if d.is_dir()]
    bit, l, tam = time.monotonic() + (40 if ic else 20), [], True
    for k0 in kok:
        for d, k, f in os.walk(k0, onerror=lambda h: None):
            k[:] = [x for x in k if not x.startswith(".") and x not in ATLA and not os.path.ismount(os.path.join(d, x))]
            for x, kl in [(x, True) for x in k] + [(x, False) for x in f]:
                if x.startswith("."):
                    continue
                ad = q in sade(x)
                if ad or ic and not kl and _icinde(Path(d) / x, q):
                    try:
                        s = os.stat(os.path.join(d, x))
                    except OSError:
                        continue
                    l.append({"ad": x, "yol": d, "klasor": kl, "tarih": s.st_mtime, "boy": s.st_size, "ic": not ad})
                if time.monotonic() > bit or len(l) >= 1000:
                    tam = False
                    break
            if not tam:
                break
    l.sort(key=lambda r: (r["ic"], not sade(r["ad"]).startswith(q), -r["tarih"]))
    return {"l": l[:300], "tam": tam and len(l) <= 300, "ev": str(Path.home())}


# ------------------------------------------------------------------ makro ve ekran klavyesi
DUZ = {"ctrl": "ctrl", "alt": "alt", "shift": "shift", "super": "logo"}
TUS = {"Enter": "Return", "Backspace": "BackSpace", "Tab": "Tab", "Escape": "Escape", "Delete": "Delete",
       "Space": "space", "ArrowLeft": "Left", "ArrowRight": "Right", "ArrowUp": "Up", "ArrowDown": "Down",
       "Home": "Home", "End": "End", "PageUp": "Prior", "PageDown": "Next", "Insert": "Insert",
       **{f"F{i}": f"F{i}" for i in range(1, 13)}}


def tus_komut(t):
    """'ctrl+shift+Enter' ya da 'ctrl+s' -> wtype komutu"""
    *m, k = str(t).split("+") if str(t) != "+" else ["+"]
    if any(x not in DUZ for x in m) or not k:
        return None
    a = ["wtype"]
    for x in m:
        a += ["-M", DUZ[x]]
    if k in TUS:
        a += ["-k", TUS[k]]
    elif len(k) == 1 and k.isprintable():
        if m and not (k.isascii() and k.isalnum()):
            return None
        # ilk tuş Escape koduna denk gelir; Türkçe harfler kaybolmasın diye öne boş bir Shift konur
        a += ["-k", k] if m else ["-k", "Shift_L", "--", k]
    else:
        return None
    return a


def yaz_komut(t):
    return ["wtype", "-d", "8", "-k", "Shift_L", "--", str(t)[:5000]]


def makrolar(_=None):
    return {"l": oku("makro.json") or [], "var": bool(shutil.which("wtype"))}


def makro_yaz(l):
    t = []
    for m in l[:20]:
        ad = []
        for q in m.get("adim", [])[:60]:
            tur, v = q.get("t"), q.get("v")
            if tur == "tus" and not tus_komut(v) or tur not in ("ac", "yaz", "tus", "bekle"):
                return "Makroda geçersiz bir adım var."
            ad.append({"t": tur, "v": v if tur == "ac" else str(v)[:5000]})
        no = int(m.get("no") or 0)
        t.append({"ad": str(m.get("ad", ""))[:60], "no": no if 0 <= no <= 9 else 0, "adim": ad})
    sakla("makro.json", t)
    sistem.labwc_yaz()
    calistir("labwc", "--reconfigure")
    return ""


def makro_tuslar():
    return "".join(
        f'    <keybind key="C-A-{m["no"]}"><action name="Execute" command="gdbus call --session -d tr.zamanda.Masaustu '
        f'-o / -m tr.zamanda.Masaustu.Makro {m["no"]}"/></keybind>\n'
        for m in oku("makro.json") or [] if m.get("no"))


def wtype(k):
    if not shutil.which("wtype"):
        return eksik("wtype")
    try:
        c = subprocess.run(k, env=ORTAM, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return "Yazılamadı."
    return son(c.stderr, "Yazılamadı.") if c.returncode else ""


SOZLUK = ("mikrofon", "bt_ara", "birlikte", "genel_ara", "makrolar")
OTURUM_ISLER = {"makrolar": makrolar, "makro_yaz": makro_yaz}
ISLER = {"mikrofon": mikrofon, "mik_yap": mik_yap, "bt_ara": bt_ara, "bt_esle": bt_esle, "bt_unut": bt_unut,
         "wifi_gizli": wifi_gizli, "wifi_unut": wifi_unut, "birlikte": birlikte, "birlikte_hep": birlikte_hep,
         "genel_ara": genel_ara}
