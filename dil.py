# Lisans: GPL-3.0 (LICENSE dosyasına bak)
"""Dil: yazılar kodda Türkçe durur, gösterilirken çevrilir. Sözlükler arayuz/dil/*.js (sayfayla ortak).

Seçim Denetim Masası, Dil'den yapılır; "oto" ise bilgisayarın dili kullanılır.
Sıra: seçilen dil, yoksa İngilizce, o da yoksa Türkçe.
"""
import functools
import json
import os
import re
from pathlib import Path

VERI = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "zamanda-yolculuk"
KLASOR = Path(__file__).resolve().parent / "arayuz" / "dil"


def sistem_dili():
    """Bilgisayarın dili, tarayıcı biçiminde: tr-TR, en-US, pt-BR"""
    for k in ("LC_ALL", "LC_MESSAGES", "LANG"):
        m = re.match(r"([A-Za-z]{2,3})(?:_([A-Za-z]{2}))?(?:[.@].*)?$", os.environ.get(k) or "")
        if m:
            return m[1].lower() + (f"-{m[2].upper()}" if m[2] else "")
        if os.environ.get(k):
            return "en"  # C, POSIX
    return "tr-TR"


def secili():
    try:
        d = json.loads((VERI / "dil.json").read_text(encoding="utf-8"))
        return d if isinstance(d, str) and re.fullmatch(r"[A-Za-z0-9-]{2,20}", d) else "oto"
    except (OSError, ValueError):
        return "oto"


def kod():
    d = secili()
    k = (sistem_dili() if d == "oto" else d).split("-")[0].lower()
    return {"no": "nb", "nn": "nb", "tl": "fil", "iw": "he", "in": "id", "mo": "ro"}.get(k, k)


@functools.lru_cache(4)
def sozluk(k):
    s = {}
    for d in {"tr": (), "az": ("az",)}.get(k, ("en", k)):  # Azerbaycan Türkçesinde eksik olan Türkçe görünür
        try:
            m = (KLASOR / f"{d}.js").read_text(encoding="utf-8")
            s.update(json.loads(m[m.index("={", 20) + 1:].rstrip().rstrip(";")))
        except (OSError, ValueError):
            pass
    kalip = []
    for a, b in s.items():
        if "{0}" in a:
            p = re.split(r"\{(\d)\}", a)
            kalip.append((re.compile("([\\s\\S]*?)".join(map(re.escape, p[::2]))), [int(x) for x in p[1::2]], b, sum(map(len, p[::2]))))
    return s, sorted(kalip, key=lambda q: -q[3])


def t(yazi):
    """Yazının seçili dildeki karşılığı; yoksa kendisi."""
    s, kalip = sozluk(kod())
    if not s or not yazi:
        return yazi
    if yazi in s:
        return s[yazi]
    for d, no, b, _ in kalip:
        m = d.fullmatch(yazi)
        if m:
            return re.sub(r"\{(\d)\}", lambda q: t(m[no.index(int(q[1])) + 1]) if int(q[1]) in no else "", b)
    return yazi


def yaz(k):
    if k != "oto" and not re.fullmatch(r"[A-Za-z0-9-]{2,20}", str(k)):
        return "Geçersiz ayar."
    VERI.mkdir(parents=True, exist_ok=True)
    g = VERI / "dil.json.yeni"
    g.write_text(json.dumps(k), encoding="utf-8")
    g.replace(VERI / "dil.json")
    return ""
