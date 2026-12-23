#!/usr/bin/env bash
# Lisans: GPL-3.0 (LICENSE dosyasına bak)
# Zamanda Yolculuk kurulumu.
#   bash kur.sh          eksik paketleri ve programı kurar, uygulama menüsüne ve giriş ekranına ekler
#   bash kur.sh kaldir   programı siler (ayarların durur)
# Program /opt/zamanda-yolculuk içine kurulur; bu klasör kurulumdan sonra gerekmez, silinebilir.
# Bilgisayardaki bütün kullanıcılar kullanabilir. Fedora, Debian/Ubuntu/Mint, Arch/Manjaro ve openSUSE.
# KDE, GNOME ve ayarları değişmez.
set -euo pipefail
{   # süslü ayraç: betik çalışırken kendisi silinse ya da değişse de sonu bozulmasın
cd "$(dirname "$(readlink -f "$0")")"
BURASI=$PWD
D="${LC_ALL:-${LC_MESSAGES:-${LANG:-tr}}}"
de() { if [[ $D == tr* ]]; then echo "$1"; else echo "$2"; fi; }  # de "Türkçesi" "English"
HEDEF=/opt/zamanda-yolculuk
KOMUT=/usr/local/bin/zamanda-yolculuk
KISAYOL=/usr/local/share/applications/zamanda-yolculuk.desktop
ESKI_KISAYOL="${XDG_DATA_HOME:-$HOME/.local/share}/applications/zamanda-yolculuk.desktop"
VERI="${XDG_DATA_HOME:-$HOME/.local/share}/zamanda-yolculuk"
OTURUM=/usr/share/wayland-sessions/zamanda-yolculuk.desktop
[[ -e /run/ostree-booted ]] && OTURUM=/usr/local/share/wayland-sessions/zamanda-yolculuk.desktop

if [[ $EUID -eq 0 ]]; then
    de "Bunu sudo ile değil, kendi kullanıcınla çalıştır: bash kur.sh" "Don't run this with sudo, run it as your own user: bash kur.sh"
    exit 1
fi

if [[ ${1:-} == kaldir || ${1:-} == remove ]]; then
    cd /
    rm -f "$ESKI_KISAYOL"
    sudo rm -f "$OTURUM" "$KISAYOL" "$KOMUT"
    sudo rm -rf /opt/zamanda-yolculuk /opt/zamanda-yolculuk.yeni /opt/zamanda-yolculuk.eski
    de "Zamanda Yolculuk kaldırıldı." "Time Travel was removed."
    de "Ayarlarını da silmek istersen şu klasörü sil: $VERI" "To delete your settings too, delete this folder: $VERI"
    de "Kurulan paketler duruyor: labwc gtklock swaylock swayidle swaybg grim slurp wf-recorder wlr-randr wl-clipboard ve PyQt6 WebEngine" "Installed packages are kept: labwc gtklock swaylock swayidle swaybg grim slurp wf-recorder wlr-randr wl-clipboard and PyQt6 WebEngine"
    exit 0
fi

# --- hangi Linux, hangi paket yöneticisi
KIM=" $( (. /etc/os-release 2>/dev/null; echo "${ID:-} ${ID_LIKE:-}") | tr 'A-Z' 'a-z') "
YON=
case $KIM in
    *" fedora "*|*" rhel "*|*" centos "*) YON=dnf ;;
    *" debian "*|*" ubuntu "*) YON=apt-get ;;
    *" arch "*) YON=pacman ;;
    *suse*) YON=zypper ;;
esac
if [[ -z $YON ]] || ! command -v "$YON" >/dev/null; then
    YON=
    for y in dnf apt-get pacman zypper; do command -v $y >/dev/null && { YON=$y; break; }; done
fi
[[ -e /run/ostree-booted ]] && YON=ostree

# paketin adı bu Linux'ta ne: ad <Fedora> <Debian/Ubuntu> <Arch> <openSUSE>
ad() {
    case $YON in dnf|ostree) echo "$1" ;; apt-get) echo "$2" ;; pacman) echo "$3" ;; zypper) echo "$4" ;; *) echo "$1" ;; esac
}
var() { command -v "$1" >/dev/null; }
# yardımcı hizmetlerin klasörü her Linux'ta başka
hizmet() {
    local d
    for d in /usr/libexec /usr/lib/gvfs /usr/lib /usr/libexec/gvfs /usr/lib/bluetooth /usr/libexec/bluetooth; do
        [[ -x $d/$1 ]] && return 0
    done
    return 1
}
EKSIK=()
ekle() { local p; for p in $(ad "$@"); do [[ " ${EKSIK[*]} " == *" $p "* ]] || EKSIK+=("$p"); done; }
ayni() { ekle "$1" "$1" "$1" "$1"; }

/usr/bin/python3 -c 'import PyQt6.QtWebEngineWidgets, PyQt6.QtWebChannel, PyQt6.QtDBus' 2>/dev/null \
    || ekle python3-pyqt6-webengine python3-pyqt6.qtwebengine python-pyqt6-webengine python3-PyQt6-WebEngine
/usr/bin/python3 -c 'from gi.repository import Gio' 2>/dev/null \
    || ekle python3-gobject-base python3-gi python-gobject python3-gobject
for p in labwc swaylock gtklock swayidle grim wtype slurp wf-recorder wlr-randr swaybg; do var $p || ayni $p; done
var Xwayland   || ekle xorg-x11-server-Xwayland xwayland xorg-xwayland xwayland
var ffmpeg     || ekle ffmpeg-free ffmpeg ffmpeg ffmpeg
var wl-paste   || ayni wl-clipboard
var mkfs.exfat || ayni exfatprogs
var wpctl      || ayni wireplumber
var pactl      || ekle pulseaudio-utils pulseaudio-utils libpulse pulseaudio-utils
var gio        || ekle glib2 libglib2.0-bin glib2 glib2-tools
var nmcli      || ekle NetworkManager network-manager networkmanager NetworkManager
var bluetoothctl || ekle bluez bluez bluez-utils bluez
hizmet gvfsd-mtp  || ekle gvfs-mtp gvfs-backends gvfs-mtp gvfs-backends
hizmet gvfsd-smb  || ekle gvfs-smb gvfs-backends gvfs-smb gvfs-backend-samba
hizmet gvfsd-fuse || ekle gvfs-fuse gvfs-fuse gvfs gvfs-fuse
hizmet accounts-daemon || [[ -x /usr/lib/accountsservice/accounts-daemon ]] || ayni accountsservice
var openssl    || ayni openssl
hizmet obexd      || ekle bluez-obexd bluez-obexd bluez-obex bluez-obexd
[[ -e /usr/share/xdg-desktop-portal/portals/wlr.portal ]] || ayni xdg-desktop-portal-wlr
[[ -e /usr/share/xdg-desktop-portal/portals/gtk.portal ]] || ayni xdg-desktop-portal-gtk
[[ $YON == pacman ]] && { var checkupdates || EKSIK+=(pacman-contrib); }
bash oturum/onay-bul.sh >/dev/null || ekle polkit-kde mate-polkit polkit-gnome polkit-gnome  # parola penceresi

kur() {  # $@ paketler
    case $YON in
        dnf) sudo dnf install "$@" ;;
        apt-get) sudo apt-get install "$@" ;;
        pacman) sudo pacman -S --needed "$@" ;;
        zypper) sudo zypper install "$@" ;;
    esac
}
if (( ${#EKSIK[@]} )); then
    de "Kurulacak paketler: ${EKSIK[*]}" "Packages to install: ${EKSIK[*]}"
    case $YON in
        dnf)  # bulunamayan bir paket ötekilerin kurulmasını engellemesin
            A=(); dnf install --help 2>/dev/null | grep -q -- --skip-unavailable && A=(--skip-unavailable)
            kur "${A[@]}" "${EKSIK[@]}" ;;
        apt-get|pacman|zypper)
            [[ $YON == apt-get ]] && { sudo apt-get update || true; }
            VAR=(); YOK=()
            for p in "${EKSIK[@]}"; do
                case $YON in
                    apt-get) [[ $(LC_ALL=C apt-cache policy "$p" 2>/dev/null) =~ Candidate:\ [^\(] ]] ;;
                    pacman) pacman -Si "$p" >/dev/null 2>&1 ;;
                    zypper) zypper --non-interactive search --match-exact --provides "$p" >/dev/null 2>&1 ;;
                esac && VAR+=("$p") || YOK+=("$p")
            done
            (( ${#VAR[@]} )) && kur "${VAR[@]}"
            (( ${#YOK[@]} )) && de "Bu Linux'un deposunda bulunamadı: ${YOK[*]}" "Not found in this Linux's repositories: ${YOK[*]}" ;;
        ostree)
            de "Bu Linux'ta paketler bütün sisteme katılır. Önce şunu çalıştır, bilgisayarı yeniden başlat," "On this Linux packages are layered onto the whole system. First run this, restart the computer,"
            de "sonra bu betiği bir daha çalıştır:" "then run this script again:"
            echo "  rpm-ostree install --idempotent ${EKSIK[*]}"
            exit 1 ;;
        *)
            de "Bu Linux'un paket yöneticisini tanımıyorum. Yukarıdaki paketleri kendin kurup betiği yeniden çalıştır." "I don't know this Linux's package manager. Install the packages above yourself and run the script again."
            exit 1 ;;
    esac
fi

# bunlar olmadan oturum açılamaz
/usr/bin/python3 -c 'import PyQt6.QtWebEngineWidgets, PyQt6.QtWebChannel, PyQt6.QtDBus' 2>/dev/null || {
    de "PyQt6 WebEngine kurulamadı, program onsuz çalışmaz. Bu Linux'un sürümü eski olabilir." "PyQt6 WebEngine could not be installed and the program needs it. This Linux release may be too old."; exit 1; }
LABWC=$(command -v labwc || true)

de "Program kuruluyor (parolanı sorabilir)." "Installing the program (it may ask for your password)."
if [[ $BURASI != "$HEDEF" ]]; then
    sudo bash "$BURASI/oturum/yerlestir.sh" "$BURASI"
fi
yaz() { sudo mkdir -p "$(dirname "$1")" </dev/null; sudo tee "$1" >/dev/null; sudo chmod "$2" "$1"; }

yaz "$KOMUT" 755 <<SON
#!/usr/bin/env bash
# zamanda-yolculuk          masaüstünü pencere içinde açar
# zamanda-yolculuk kaldir   programı siler
[[ \${1:-} == kaldir || \${1:-} == remove ]] && exec bash $HEDEF/kur.sh kaldir
exec /usr/bin/python3 $HEDEF/zaman.py "\$@"
SON
yaz "$KISAYOL" 644 <<SON
[Desktop Entry]
Type=Application
Name=Time Travel
Name[tr]=Zamanda Yolculuk
Comment=Windows 3.1 style desktop (inside a window)
Comment[tr]=Windows 3.1 havasında masaüstü (pencere içinde)
Exec=$KOMUT
Icon=$HEDEF/simge.png
Terminal=false
Categories=System;
StartupWMClass=zamanda-yolculuk
SON
rm -f "$ESKI_KISAYOL"  # eskiden proje klasörünü gösteriyordu
command -v update-desktop-database >/dev/null && sudo update-desktop-database "$(dirname "$KISAYOL")" 2>/dev/null || true

if [[ -z $LABWC ]]; then
    de "labwc bulunamadı. Uygulama menüsüne eklendi (pencere içinde çalışır), giriş ekranına eklenmedi." "labwc was not found. Added to the application menu (runs inside a window), not to the login screen."
    exit 0
fi
yaz "$OTURUM" 644 <<SON
[Desktop Entry]
Type=Application
Name=Time Travel
Name[tr]=Zamanda Yolculuk
Comment=Windows 3.1 style desktop
Comment[tr]=Windows 3.1 havasında masaüstü
Exec=/usr/bin/bash $HEDEF/oturum/baslat.sh
TryExec=$LABWC
DesktopNames=labwc;wlroots
SON

echo
de "Hazır. Program $HEDEF içine kuruldu." "Done. The program is installed in $HEDEF."
de "Oturumu kapat, giriş ekranında oturum listesinden \"Zamanda Yolculuk\"u seç." "Log out and choose \"Time Travel\" from the session list on the login screen."
de "Geri dönmek için aynı listeden eski masaüstünü (KDE Plasma, GNOME…) seç." "To go back, choose your old desktop (KDE Plasma, GNOME…) from the same list."
de "Kaldırmak için: zamanda-yolculuk kaldir" "To uninstall: zamanda-yolculuk remove"
exit 0
}
