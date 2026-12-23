# Lisans: GPL-3.0 (LICENSE dosyasına bak)
"""Bilgisayarda kurulu programları (.desktop dosyaları) bulur ve klasörlere ayırır.

Yalnız okur, hiçbir şeyi değiştirmez. Dışarıdan bir kütüphane gerekmez.
Denemek için:  python3 programlar.py
"""
import os
import re
import shlex
import shutil
from pathlib import Path

TEMEL, DENETIM = "Temel Uygulamalar", "Denetim Masası"
GRUPLAR = [TEMEL, "Donatılar", DENETIM, "Oyunlar", "İnternet", "Programlama",
           "Yapay Zekâ", "Ofis", "Resim ve Video", "Wine"]
YAPAY = ("claude", "chatgpt", "openai", "gemini", "copilot", "ollama", "lmstudio",
         "lm-studio", "jan.ai", "gpt4all", "perplexity", "cursor")


def klasorler():
    """Program tanımlarının durduğu yerler, önceliği yüksek olan önce."""
    ev = Path.home()
    yerler = [Path(os.environ.get("XDG_DATA_HOME") or ev / ".local/share")]
    yerler.append(ev / ".local/share/flatpak/exports/share")
    yerler.append(Path("/var/lib/flatpak/exports/share"))
    for p in (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":"):
        if p:
            yerler.append(Path(p))
    sonuc = []
    for y in yerler:
        y = y / "applications"
        if y not in sonuc:
            sonuc.append(y)
    return sonuc


def oku(yol):
    """[Desktop Entry] bölümünü sözlük olarak döndürür; dosya bozuksa None."""
    bilgi, icinde = {}, False
    try:
        metin = Path(yol).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    for satir in metin.splitlines():
        satir = satir.strip()
        if satir.startswith("["):
            if icinde:
                break
            icinde = satir == "[Desktop Entry]"
        elif icinde and "=" in satir and not satir.startswith("#"):
            k, _, v = satir.partition("=")
            bilgi.setdefault(k.strip(), v.strip())
    return bilgi or None


def yerel(b, anahtar, dil):
    """Name[tr_TR], Name[tr], Name sırasıyla dener."""
    for d in (dil, dil.split("_")[0]):
        if b.get(f"{anahtar}[{d}]"):
            return kacis(b[f"{anahtar}[{d}]"])
    return kacis(b.get(anahtar, ""))


def kacis(s):
    return s.replace("\\s", " ").replace("\\n", " ").replace("\\t", " ").replace("\\\\", "\\").strip()


def evet(b, k):
    return b.get(k, "").lower() == "true"


def gorunur(b):
    if b.get("Type", "Application") != "Application" or not b.get("Name"):
        return False
    if evet(b, "NoDisplay") or evet(b, "Hidden"):
        return False
    if not b.get("Exec") and not evet(b, "DBusActivatable"):
        return False
    # OnlyShowIn / NotShowIn'e bakılmaz: KDE, GNOME, Cinnamon, XFCE, MATE... hangi masaüstü
    # kuruluysa onun programları da görünsün diye
    dene = b.get("TryExec")
    return not dene or bool(shutil.which(dene))


def grupla(kimlik, b):
    tur = {x for x in b.get("Categories", "").split(";") if x}
    ad, komut = b.get("Name", "").lower(), b.get("Exec", "").lower()
    kim = kimlik.lower()
    if any(y in kim or y in ad for y in YAPAY):
        return "Yapay Zekâ"
    try:
        ilk = os.path.basename(next((p for p in shlex.split(komut)
                                     if p != "env" and "=" not in p), ""))
    except ValueError:
        ilk = ""
    if kim.startswith("wine") or "wine" in tur or ilk.startswith("wine"):
        return "Wine"
    if "Game" in tur:
        return "Oyunlar"
    if tur & {"TerminalEmulator", "FileManager", "PackageManager", "Emulator"}:
        return TEMEL
    if "Settings" in tur or tur & {"DesktopSettings", "HardwareSettings"}:
        return DENETIM
    if tur & {"Development", "IDE", "TextEditor"} and "Development" in tur:
        return "Programlama"
    if "Office" in tur:
        return "Ofis"
    if tur & {"WebBrowser", "InstantMessaging", "Email", "Chat"}:
        return "İnternet"
    if tur & {"Graphics", "AudioVideo", "Audio", "Video"}:
        return "Resim ve Video"
    if "System" in tur:
        return TEMEL
    if "Network" in tur:
        return "İnternet"
    return "Donatılar"


def ozel_masaustu(b):
    """Program yalnız başka bir masaüstünde açılıyorsa o masaüstünün adı, yoksa boş."""
    sadece = [x for x in b.get("OnlyShowIn", "").split(";") if x]
    su_an = os.environ.get("XDG_CURRENT_DESKTOP", "").split(":")
    return "" if not sadece or set(sadece) & set(su_an) else sadece[0]


def pencere_adi(komut):
    """Steam oyunu steam_app_NUMARA, Wine programı da dosya.exe adıyla pencere açar; kısayolun
    komutundan bu adı çıkarır."""
    m = re.search(r"steam://rungameid/(\d+)|-applaunch\s+(\d+)", komut)
    if m:
        return f"steam_app_{m[1] or m[2]}"
    m = re.findall(r"""((?:[^\\/"'\s]|\\+\s)+\.exe)\b""", komut, re.I)
    return re.sub(r"\\+", "", m[-1]).lower() if m else ""


def dil_bul():
    d = (os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES")
         or os.environ.get("LANG") or "tr_TR").split(".")[0]
    return "tr_TR" if d in ("C", "POSIX", "") else d


def tara(yerler=None, dil=None):
    """{kimlik: {...}} döndürür. Aynı kimlik iki yerdeyse öncelikli yerdeki geçerlidir."""
    dil = dil or dil_bul()
    gorulen, sonuc, ikiz = set(), {}, {}
    for kok in yerler or klasorler():
        kok = Path(kok)
        if not kok.is_dir():
            continue
        for yol in sorted(kok.rglob("*.desktop")):
            kimlik = "-".join(yol.relative_to(kok).parts)[:-len(".desktop")]
            if kimlik in gorulen:
                continue
            gorulen.add(kimlik)
            b = oku(yol)
            if not b or not gorunur(b):
                continue
            sonuc[kimlik] = {"id": kimlik, "ad": yerel(b, "Name", dil)[:60],
                             "aciklama": yerel(b, "Comment", dil)[:200],
                             "grup": grupla(kimlik, b), "ikon": b.get("Icon", ""),
                             "yol": str(yol), "sinif": b.get("StartupWMClass", ""),
                             "masa": ozel_masaustu(b), "pencere": pencere_adi(b.get("Exec", ""))}
            ikiz.setdefault(b.get("Exec") or kimlik, []).append((kimlik, bool(b.get("NotShowIn"))))
    # aynı program her masaüstü için ayrı tanımlanmışsa (Sistem Ayarları gibi) biri yeter
    for l in ikiz.values():
        if len(l) > 1 and not all(h for _, h in l):
            for kimlik, haric in l:
                if haric:
                    del sonuc[kimlik]
    # aynı adlı iki program karışmasın: ikincisinin yanına kısa kimliği yazılır
    adlar = {}
    for p in sorted(sonuc.values(), key=lambda q: q["id"]):
        adlar.setdefault(p["ad"], []).append(p)
    for ad, l in adlar.items():
        for p in l[1:]:
            p["ad"] = f'{ad} ({p["id"].split(".")[-1]})'
    return sonuc


if __name__ == "__main__":
    hepsi = tara()
    for g in GRUPLAR:
        l = sorted((p["ad"] for p in hepsi.values() if p["grup"] == g), key=str.casefold)
        print(f"{g} ({len(l)}): {', '.join(l)}\n")
