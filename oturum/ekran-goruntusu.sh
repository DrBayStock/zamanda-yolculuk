#!/usr/bin/env bash
# Print Screen: ekranın görüntüsünü Resimler klasörüne kaydeder, panoya da kopyalar
#   ekran-goruntusu.sh        bütün ekran
#   ekran-goruntusu.sh alan   fareyle seçilen alan
d=$(xdg-user-dir PICTURES 2>/dev/null); [[ -z $d || $d == "$HOME" ]] && d="$HOME/Resimler"
mkdir -p "$d"
f="$d/Ekran görüntüsü $(date +%Y-%m-%d_%H-%M-%S).png"
a=()
if [[ ${1:-} == alan ]]; then
    g=$(slurp 2>/dev/null) || { echo "Vazgeçildi."; exit 0; }
    a=(-g "$g")
fi
if h=$(grim "${a[@]}" "$f" 2>&1); then
    m="Kaydedildi: $(basename "$f")"
    command -v wl-copy >/dev/null && wl-copy --type image/png < "$f" >/dev/null 2>&1
else m="Alınamadı: $h"; fi
echo "$m"
gdbus call --session -d org.freedesktop.Notifications -o /org/freedesktop/Notifications \
    -m org.freedesktop.Notifications.Notify "Ekran görüntüsü" 0 "" "Ekran görüntüsü" "$m" "[]" "{}" 5000 >/dev/null
