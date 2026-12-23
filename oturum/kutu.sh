#!/bin/sh
# Pencerenin sol üst kutusu: bir tık menü, çift tık kapat (3.1'deki gibi).
# Menü hemen açılsa ikinci tık menüye giderdi; bu yüzden tek tık çift tık süresi kadar bekler.
f="${XDG_RUNTIME_DIR:-/tmp}/zamanda-kutu"
if [ "$1" = cift ]; then echo cift >"$f"; exit; fi
n=$$; echo $n >"$f"; sleep "$(cat "${XDG_RUNTIME_DIR:-/tmp}/zamanda-cift" 2>/dev/null || echo .36)"
[ "$(cat "$f" 2>/dev/null)" = "$n" ] && exec wtype -k Shift_L -M logo -M ctrl -k F12
