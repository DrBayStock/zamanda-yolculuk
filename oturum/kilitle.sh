#!/usr/bin/env bash
# Ekranı kilitler; zaten kilitliyse dokunmaz. Kilit gerçekten kapanınca döner (uyku bunu bekler).
#   kilitle.sh giris   oturum açılırken: şifreyi sorar, doğru yazılınca döner (ayarı: Kilit ve uyku)
BURASI=$(dirname "$(readlink -f "$0")")
kilitli() { pgrep -r DRST -u "$(id -u)" -x 'gtklock|swaylock' >/dev/null; }

if [[ ${1:-} == giris ]]; then
    command -v gtklock >/dev/null || exit 0
    grep -q '"gir": *0' "${XDG_DATA_HOME:-$HOME/.local/share}/zamanda-yolculuk/bekleme.json" 2>/dev/null && exit 0
    bash "$0"
    while kilitli; do sleep .2; done
    exit 0
fi
kilitli && exit 0

yedek() {
    swaylock "$@" -c 000080 --inside-color c0c0c0 --ring-color ffffff --key-hl-color 000080 \
        --line-color 000000 --separator-color 000000 --text-color 000000 --indicator-radius 70
}

# Kullanıcı adı ve parola soran pencere. LANGUAGE=C: durum yazılarını kilit.py kendi Türkçesine çevirir.
if command -v gtklock >/dev/null && d=$(/usr/bin/env python3 "$BURASI/kilit.py"); then
    im="${XDG_RUNTIME_DIR:-/tmp}/zamanda-kilit"; rm -f "$im"
    (   # gtklock parola doğruysa 0 ile biter. Çökerse ekran kilitli kalır; o zaman eski kilit devralır
        trap '' HUP
        LANGUAGE=C GTK_THEME= gtklock -g Adwaita -x "$d/duzen.ui" -s "$d/stil.css" \
            -t '%H:%M' -D '%-d %B %A' -L "touch '$im'" ||
            { echo "gtklock kapandı, eski kilit kullanılıyor." >&2; command -v swaylock >/dev/null && yedek; }
    ) </dev/null >/dev/null 2>>"${XDG_DATA_HOME:-$HOME/.local/share}/zamanda-yolculuk/kilitekran/hata.log" &
    for _ in {1..80}; do
        [[ -e $im ]] || pgrep -r DRST -u "$(id -u)" -x swaylock >/dev/null && { rm -f "$im"; exit 0; }
        kill -0 $! 2>/dev/null || break
        sleep .1
    done
    kilitli && exit 0
fi
yedek -f
