#!/usr/bin/env bash
# Masaüstünü açar; çökerse yeniden açar, üst üste çökerse bırakır.
n=0
while (( n < 5 )) && { [[ -z ${LABWC_PID:-} ]] || kill -0 "$LABWC_PID" 2>/dev/null; }; do
    bas=$SECONDS
    /usr/bin/env python3 "$ZAMAN_YOL/zaman.py" --oturum
    (( SECONDS - bas > 30 )) && n=0
    n=$((n + 1))
    sleep 1
done
[[ -n ${LABWC_PID:-} ]] && ! kill -0 "$LABWC_PID" 2>/dev/null && exit 0
echo "Masaüstü açılamadı. Boş yere sağ tıklayıp menüden çıkabilirsin."
