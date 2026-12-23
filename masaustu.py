# Lisans: GPL-3.0 (LICENSE dosyasına bak)
"""Masaüstü klasöründeki kısayollar, dosyalar ve klasörler (KDE ya da Cinnamon'da
masaüstünde görünenlerin aynısı). Yalnız okur; dosyaları taşımaz, silmez."""
import os
from pathlib import Path

import programlar

EN_COK = 200
RESIM = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}


def klasor():
    """XDG masaüstü klasörü: Türkçe sistemde ~/Masaüstü."""
    ev = Path.home()
    try:
        ayar = Path(os.environ.get("XDG_CONFIG_HOME") or ev / ".config") / "user-dirs.dirs"
        for s in ayar.read_text(encoding="utf-8").splitlines():
            if s.startswith("XDG_DESKTOP_DIR="):
                y = Path(s.split("=", 1)[1].strip().strip('"').replace("$HOME", str(ev)))
                # klasör kapatılmışsa ev klasörünü gösterir; onu masaüstüne dökmeyiz
                return y if y.is_dir() and y.resolve() != ev.resolve() else None
    except OSError:
        pass
    return next((ev / a for a in ("Masaüstü", "Desktop") if (ev / a).is_dir()), None)


def guvenli(yol):
    """Çalıştırma izni olan ya da sistemdeki bir programa bağlanan kısayol."""
    gercek = yol.resolve()
    return os.access(yol, os.X_OK) or any(gercek.is_relative_to(k.resolve())
                                          for k in programlar.klasorler())


def oge(yol, dil):
    o = {"id": yol.name, "ad": yol.name, "tur": "dosya", "ikon": "", "guven": True, "komut": ""}
    if yol.is_dir():
        return o | {"tur": "klasor", "ikon": "folder", "yol": str(yol)}
    if yol.suffix == ".desktop":
        b = programlar.oku(yol)
        if b and b.get("Type") == "Link":
            return o | {"tur": "bag", "ad": programlar.yerel(b, "Name", dil) or yol.stem,
                        "ikon": b.get("Icon", ""), "komut": b.get("URL") or b.get("URL[$e]", "")}
        if b and b.get("Exec"):
            return o | {"tur": "program", "ad": programlar.yerel(b, "Name", dil) or yol.stem,
                        "ikon": b.get("Icon", ""), "komut": b["Exec"][:300],
                        "guven": guvenli(yol)}
    return o


def tara():
    k = klasor()
    if not k:
        return []
    dil = programlar.dil_bul()
    try:
        l = [oge(y, dil) for y in k.iterdir() if not y.name.startswith(".") and y.exists()]
    except OSError:
        return []
    sira = {"klasor": 0, "program": 1, "bag": 1, "dosya": 2}
    return sorted(l, key=lambda o: (sira[o["tur"]], o["ad"].casefold()))[:EN_COK]


def bul(ad):
    """Yalnız masaüstü klasörünün içindeki bir ad kabul edilir."""
    k = klasor()
    if not k or "/" in ad or ad in ("", ".", ".."):
        return None
    y = k / ad
    return y if y.exists() else None
