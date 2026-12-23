#!/usr/bin/env bash
# Lisans: GPL-3.0 (LICENSE dosyasına bak)
# Tanı: yalnız okur, sonucu ~/.local/share/zamanda-yolculuk/tani.txt dosyasına yazar. İnternete bir şey göndermez.
#   bash tani.sh
cd "$(dirname "$(readlink -f "$0")")"
T="${XDG_DATA_HOME:-$HOME/.local/share}/zamanda-yolculuk"; mkdir -p "$T"
s=$(sed -n 's/^SURUM = "\(.*\)"/\1/p' zaman.py)
[[ ${1:-} == kendi ]] && grep -qsx "SURUM = \"$s\"" "$T/tani.txt" && exit 0
{
date; grep '^SURUM' zaman.py
echo "== oturum: $XDG_CURRENT_DESKTOP $XDG_SESSION_TYPE $WAYLAND_DISPLAY"
echo "== paketler"; if command -v rpm >/dev/null && rpm -q rpm >/dev/null 2>&1; then rpm -q labwc xdg-desktop-portal xdg-desktop-portal-wlr xdg-desktop-portal-kde xdg-desktop-portal-gtk wf-recorder slurp swaybg pipewire wireplumber
elif command -v dpkg-query >/dev/null; then dpkg-query -W labwc "xdg-desktop-portal*" wf-recorder slurp swaybg pipewire wireplumber
else pacman -Q labwc xdg-desktop-portal xdg-desktop-portal-wlr wf-recorder slurp swaybg pipewire wireplumber; fi
echo "== portal"; systemctl --user --no-pager -l status xdg-desktop-portal xdg-desktop-portal-wlr graphical-session.target 2>&1 | head -60
echo "== portal birimi"; systemctl --user cat xdg-desktop-portal.service 2>&1 | grep -v '^#'
echo "== portal tanımları"; ls /usr/share/xdg-desktop-portal /usr/share/xdg-desktop-portal/portals 2>&1; cat /usr/share/xdg-desktop-portal/labwc-portals.conf 2>&1
echo "== oturum kaydı"; grep -v 'XF86\|xkbcomp' "${XDG_DATA_HOME:-$HOME/.local/share}/zamanda-yolculuk/oturum.log" | tail -60
echo "== çalışmayan hizmetler"; systemctl --user --no-pager --failed
echo "== ekran"; wlr-randr 2>&1 | head -30
echo "== cüzdan"; ps -eo comm= | grep -i "kwallet\|ksecret"; echo "pam: ${PAM_KWALLET5_LOGIN:+var}"; ls /usr/libexec/pam_kwallet_init 2>&1
} > "$T/tani.txt" 2>&1
# ekranın görüntüsü yalnız elle çalıştırınca
[[ ${1:-} != kendi ]] && command -v grim >/dev/null && grim "$T/tani.png" 2>>"$T/tani.txt"
echo "Bitti. Sonuç: $T/tani.txt"
