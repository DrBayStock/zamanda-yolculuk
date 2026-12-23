#!/usr/bin/env bash
# Ekran videosu: ekran-video.sh tam|alan [ses]   başlatır
#                ekran-video.sh dur              bitirir
#                ekran-video.sh bak              kayıt sürüyor mu
pid="${XDG_RUNTIME_DIR:-/tmp}/zamanda-video.pid"
surer() { [[ -s $pid ]] && [[ $(ps -o comm= -p "$(head -1 "$pid")" 2>/dev/null) == wf-recorder ]]; }
bildir() {
    echo "$1"
    gdbus call --session -d org.freedesktop.Notifications -o /org/freedesktop/Notifications \
        -m org.freedesktop.Notifications.Notify "Ekran videosu" 0 "" "Ekran videosu" "$1" "[]" "{}" 5000 >/dev/null 2>&1
}
case ${1:-} in
bak) surer; exit ;;
dur)
    surer || exit 0
    n=$(head -1 "$pid"); f=$(tail -1 "$pid")
    kill -INT "$n"
    for _ in {1..50}; do kill -0 "$n" 2>/dev/null || break; sleep .2; done
    rm -f "$pid"
    [[ -s $f ]] && bildir "Kaydedildi: $(basename "$f")" || bildir "Video kaydedilemedi."
    exit ;;
esac
surer && { echo "Kayıt zaten sürüyor."; exit; }
d=$(xdg-user-dir VIDEOS 2>/dev/null); [[ -z $d || $d == "$HOME" ]] && d="$HOME/Videolar"
mkdir -p "$d"
f="$d/Ekran videosu $(date +%Y-%m-%d_%H-%M-%S).webm"
# VP8 ve Opus: Fedora'nın kendi ffmpeg paketinde hazır gelir
a=(-D -c libvpx -x yuv420p -r 30 -p deadline=realtime -p cpu-used=8 -p b=6000000)
if [[ ${1:-} == alan ]]; then
    g=$(slurp 2>/dev/null) || { echo "Vazgeçildi."; exit 0; }
    a+=(-g "$g")
else
    o=$(wlr-randr --json 2>/dev/null | python3 -c 'import json,sys;print(next(e["name"] for e in json.load(sys.stdin) if e.get("enabled")))' 2>/dev/null)
    [[ -n $o ]] && a+=(-o "$o")
fi
if [[ ${2:-} == ses ]] && s=$(pactl get-default-sink 2>/dev/null) && [[ -n $s ]]; then
    a+=("--audio=$s.monitor" -C libopus -R 48000)
fi
setsid wf-recorder "${a[@]}" -f "$f" </dev/null >"${XDG_RUNTIME_DIR:-/tmp}/zamanda-video.log" 2>&1 &
n=$!
printf '%s\n%s\n' "$n" "$f" >"$pid"
sleep 1
if kill -0 "$n" 2>/dev/null; then echo "Kaydediliyor…"; else rm -f "$pid"; bildir "Kayıt başlamadı."; fi
