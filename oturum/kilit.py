#!/usr/bin/env python3
"""Kilit ekranının görünüşünü yazar: Windows 95'teki gibi kullanıcı adı ve parola soran küçük pencere.

Parolaya bu dosya hiç dokunmaz; kilidi ve parola denetimini gtklock yapar. Buradan yalnız
düzen (duzen.ui) ve renkler (stil.css) çıkar. Çıktı: iki dosyanın durduğu klasör.
"""
import json
import os
import pwd
import re
import sys
from html import escape
from pathlib import Path

BURASI = Path(__file__).resolve().parent
sys.path.insert(0, str(BURASI.parent))
from dil import t  # noqa: E402
VERI = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "zamanda-yolculuk"


def nesne(sinif, kimlik="", ozellik=None, ic="", ek=""):
    o = "".join(f'<property name="{a.replace("_", "-")}">{escape(str(d))}</property>' for a, d in (ozellik or {}).items())
    s = f'<style><class name="{ek}"/></style>' if ek else ""
    k = f' id="{kimlik}"' if kimlik else ""
    ad = f'<property name="name">{kimlik}</property>' if kimlik else ""
    return f'<object class="{sinif}"{k}>{ad}{o}{ic}{s}</object>'


def cocuk(n, tur="", **yer):
    p = "".join(f'<property name="{a.replace("_", "-")}">{d}</property>' for a, d in yer.items())
    return f'<child{tur}>{n}{f"<packing>{p}</packing>" if p else ""}</child>'


def durum_yazisi(kaynak, ek, yazi):
    """gtklock'un Türkçesi yok: kendi (gizli) yazısı değişince bizim kutunun adı değişir, stil onu görünür yapar."""
    return ('<object class="GtkBox"><property name="name" bind-source="%s" bind-property="label" '
            'bind-flags="sync-create"/>%s</object>') % (
        kaynak, cocuk(nesne("GtkLabel", "", {"label": t(yazi), "xalign": 0}, ek=ek)))


def duzen(kullanici):
    etiket = lambda y: nesne("GtkLabel", "", {"label": t(y), "xalign": 0, "use_underline": 0}, ek="etiket")
    gizli = lambda k: cocuk(nesne("GtkLabel", k, {"no_show_all": 1, "visible": 0}))
    parola = nesne("GtkEntry", "input-field", {
        "visibility": 0, "caps_lock_warning": 0, "input_purpose": "password", "width_request": 300, "has_focus": 1},
        '<signal name="activate" handler="window_pw_check"/>')
    tamam = nesne("GtkButton", "unlock-button", {"label": t("Tamam"), "valign": "start", "width_request": 104},
                  '<signal name="clicked" handler="window_pw_check"/>')
    form = "".join((
        cocuk(nesne("GtkLabel", "input-label", {"label": t("Devam etmek için şifreni yaz."), "xalign": 0}),
              left_attach=0, top_attach=0, width=2),
        cocuk(etiket("Kullanıcı adı:"), left_attach=0, top_attach=1),
        cocuk(nesne("GtkEntry", "kullanici", {"text": kullanici, "editable": 0, "can_focus": 0}),
              left_attach=1, top_attach=1),
        cocuk(etiket("Şifre:"), left_attach=0, top_attach=2),
        cocuk(parola, left_attach=1, top_attach=2),
        cocuk(nesne("GtkBox", "", {"orientation": "vertical", "height_request": 40},
                    cocuk(durum_yazisi("error-label", "yanlis", "Şifre yanlış, yeniden dene.")) +
                    cocuk(durum_yazisi("warning-label", "buyuk", "Büyük harf (Caps Lock) açık.")) +
                    gizli("error-label") + gizli("warning-label")), left_attach=1, top_attach=3),
        cocuk(nesne("GtkRevealer", "message-revealer", {"transition_type": "none", "no_show_all": 1},
                    cocuk(nesne("GtkScrolledWindow", "message-scrolled-window",
                                {"hscrollbar_policy": "never", "max_content_height": 160, "propagate_natural_height": 1},
                                cocuk(nesne("GtkViewport", "", {}, cocuk(nesne(
                                    "GtkBox", "message-box", {"orientation": "vertical"}))))))),
              left_attach=0, top_attach=4, width=2)))
    ic = nesne("GtkBox", "govde", {"spacing": 18}, "".join((
        cocuk(nesne("GtkImage", "", {"file": BURASI / "paylas/kilit.png", "valign": "start"})),
        cocuk(nesne("GtkGrid", "body-grid", {"row_spacing": 9, "column_spacing": 12}, form)),
        cocuk(tamam))))
    pencere = nesne("GtkBox", "pencere", {"orientation": "vertical"}, "".join((
        cocuk(nesne("GtkLabel", "baslik", {"label": t("Zamanda Yolculuk'a Hoş Geldin")})), cocuk(ic))))
    # öteki ekranda pencere gizlenir, gtklock açık olanı kendisi seçer
    acilir = nesne("GtkRevealer", "body-revealer",
                   {"transition_type": "none", "reveal_child": 0, "halign": "center", "valign": "center"}, cocuk(pencere))
    saat = nesne("GtkBox", "info-box", {"halign": "end", "valign": "start", "margin": 20}, cocuk(nesne(
        "GtkBox", "time-box", {"orientation": "vertical"},
        cocuk(nesne("GtkLabel", "clock-label")) + cocuk(nesne("GtkLabel", "date-label")))))
    kok = nesne("GtkOverlay", "window-box", {"hexpand": 1, "vexpand": 1},
                cocuk(nesne("GtkBox")) + cocuk(acilir, ' type="overlay"') + cocuk(saat, ' type="overlay"'))
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<interface>{kok}</interface>\n'


def renkler():
    try:
        t = json.loads((VERI / "tema.json").read_text())
        if len(t) == 4 and all(re.fullmatch(r"#[0-9a-fA-F]{6}", c) for c in t):
            return t
    except (OSError, ValueError, TypeError):
        pass
    return ["#000000", "#ffffff", "#c0c0c0", "#000080"]


def stil(murekkep, kagit, zemin, vurgu):
    acik = sum(int(vurgu[i:i + 2], 16) * k for i, k in ((1, .299), (3, .587), (5, .114))) > 150
    return f"""* {{ all: unset; font-family: "Zaman Yazi", "DM Mono", monospace; font-size: 15px; color: {murekkep}; }}
window, window.background {{ background-color: {zemin}; }}
#pencere {{ background-color: #c0c0c0; border: 2px solid {murekkep};
    box-shadow: inset 2px 2px #ffffff, inset -2px -2px #808080; padding: 4px; }}
#baslik {{ background-color: {vurgu}; color: {"#000000" if acik else "#ffffff"}; padding: 5px 12px;
    font-family: "Zaman Baslik", "Pixelify Sans", sans-serif; font-weight: bold; font-size: 19px; }}
#govde {{ padding: 20px 18px 10px; }}
#govde label {{ color: #000000; }}
entry {{ background-color: #ffffff; color: #000000; border: 2px solid #000000; padding: 5px 8px; min-height: 22px;
    box-shadow: inset 2px 2px #808080; caret-color: #000000; }}
entry selection {{ background-color: {vurgu}; color: #ffffff; }}
#kullanici {{ background-color: #ffffff; }}
#input-field:disabled {{ background-color: #dfdfdf; }}
button {{ background-color: #c0c0c0; border: 2px solid #000000; padding: 6px 14px;
    box-shadow: inset 2px 2px #ffffff, inset -2px -2px #808080; }}
button:focus {{ outline: 1px dotted #000000; outline-offset: -7px; }}
button:active {{ box-shadow: inset 2px 2px #808080; }}
button:disabled label {{ color: #808080; }}
.yanlis, .buyuk {{ font-size: 0; }}
#Login\\20 failed .yanlis {{ font-size: 14px; color: #a00000; font-weight: bold; }}
#Caps\\20 Lock\\20 is\\20 on .buyuk {{ font-size: 14px; }}
infobar {{ padding: 4px 0; }}
#time-box {{ background-color: {kagit}; border: 2px solid {murekkep}; box-shadow: 2px 2px {murekkep}; padding: 6px 14px; }}
#clock-label {{ font-family: "Zaman Baslik", "Pixelify Sans", sans-serif; font-weight: bold; font-size: 24px; }}
#date-label {{ font-size: 13px; }}
"""


def main():
    d = VERI / "kilitekran"
    d.mkdir(parents=True, exist_ok=True)
    k = pwd.getpwuid(os.getuid()).pw_name
    for ad, m in (("duzen.ui", duzen(k)), ("stil.css", stil(*renkler()))):
        g = d / (ad + ".yeni")
        g.write_text(m, encoding="utf-8")
        g.replace(d / ad)
    print(d)


if __name__ == "__main__":
    sys.exit(main())
