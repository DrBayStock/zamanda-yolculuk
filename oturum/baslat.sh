#!/usr/bin/env bash
# Zamanda Yolculuk oturumunu başlatır. Giriş ekranı bunu çalıştırır.
BURASI=$(dirname "$(readlink -f "$0")")
VERI="${XDG_DATA_HOME:-$HOME/.local/share}/zamanda-yolculuk"
mkdir -p "$VERI/labwc"
exec >"$VERI/oturum.log" 2>&1
echo "Oturum: $(date)"

cp "$BURASI"/labwc/* "$VERI/labwc/"
export ZAMAN_YOL="$(dirname "$BURASI")"
export ZAMAN_LABWC="$VERI/labwc"

export XDG_SESSION_TYPE=wayland
export XDG_CURRENT_DESKTOP=labwc:wlroots
# Chrome ve benzerleri kayıtlı girişlerini KDE'de cüzdanda (KWallet) saklar. Sona KDE eklenince
# burada da aynı cüzdana bakarlar; ilk sıradaki masaüstü yine labwc'dir.
if command -v kwalletd6 >/dev/null || command -v ksecretd >/dev/null; then
    export XDG_CURRENT_DESKTOP=labwc:wlroots:KDE KDE_SESSION_VERSION=6
fi
export XDG_SESSION_DESKTOP=zamanda-yolculuk
export XDG_DATA_DIRS="$VERI/paylas:$BURASI/paylas:${XDG_DATA_DIRS:-/usr/local/share:/usr/share}"
export XDG_MENU_PREFIX="${XDG_MENU_PREFIX:-plasma-}"
export QT_QPA_PLATFORMTHEME="${QT_QPA_PLATFORMTHEME:-kde}"
export MOZ_ENABLE_WAYLAND=1
export _JAVA_AWT_WM_NONREPARENTING=1

# klavye düzeni bilgisayarın ayarından alınır (bulunamazsa Türkçe)
if [[ -z ${XKB_DEFAULT_LAYOUT:-} ]]; then
    durum=$(LC_ALL=C localectl status 2>/dev/null)
    XKB_DEFAULT_LAYOUT=$(sed -n 's/^ *X11 Layout: *//p' <<<"$durum")
    XKB_DEFAULT_VARIANT=$(sed -n 's/^ *X11 Variant: *//p' <<<"$durum")
    export XKB_DEFAULT_LAYOUT="${XKB_DEFAULT_LAYOUT:-tr}" XKB_DEFAULT_VARIANT
fi

# pencere başlıklarının ve kilit ekranının yazıları
yazi="${XDG_DATA_HOME:-$HOME/.local/share}/fonts/zamanda-yolculuk"
if ! diff -rq "$BURASI/paylas/yazi" "$yazi" >/dev/null 2>&1; then
    mkdir -p "$yazi" && cp "$BURASI"/paylas/yazi/* "$yazi/" && fc-cache "$yazi" 2>/dev/null
fi

# kayıtlı klavye ayarı
(cd "$ZAMAN_YOL" && /usr/bin/env python3 -c "import sistem; sistem.labwc_yaz()") || echo "Klavye ayarı okunamadı."

{  # süslü ayraç: oturum açıkken bu dosya güncellense de sonu bozulmasın
labwc -C "$VERI/labwc"
kod=$?
# işareti geri al, sonraki oturum (KDE) kendi portalını temiz başlatsın
systemctl --user stop zamanda-oturum.target graphical-session.target 2>/dev/null
rm -f "${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/systemd/user/zamanda-oturum.target"
systemctl --user daemon-reload 2>/dev/null
exit $kod
}
