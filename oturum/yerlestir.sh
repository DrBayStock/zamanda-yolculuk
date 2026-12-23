#!/usr/bin/env bash
# Programı sistemdeki kendi yerine koyar: /opt/zamanda-yolculuk
#   yerlestir.sh <kaynak klasör>    (yönetici olarak; kur.sh ve sürüm güncelleme çağırır)
# Önce yan klasöre kopyalar, en son yer değiştirir: yarıda kesilirse eskisi çalışmaya devam eder.
set -euo pipefail
HEDEF=/opt/zamanda-yolculuk
[[ $EUID -eq 0 ]] || { echo "Yönetici izni gerekiyor."; exit 1; }
K=$(readlink -f "${1:?kaynak klasör gerekli}")
[[ $K != "$HEDEF" ]] || { echo "Kaynak ile hedef aynı."; exit 1; }
for d in zaman.py sistem.py kur.sh arayuz/index.html dil.py oturum/baslat.sh oturum/yerlestir.sh; do
    [[ -f $K/$d ]] || { echo "Eksik dosya: $d"; exit 1; }
done
umask 022
cd /
mkdir -p /opt
rm -rf "$HEDEF.yeni"
[[ -e $HEDEF || ! -e $HEDEF.eski ]] || mv "$HEDEF.eski" "$HEDEF"  # önceki sefer tam yer değişirken kesilmişse
rm -rf "$HEDEF.eski"
trap 'rm -rf "$HEDEF.yeni"' EXIT
mkdir "$HEDEF.yeni"
tar -C "$K" --exclude=__pycache__ --exclude=_to_delete --exclude=.git --exclude=.yeni-surum \
    --exclude=tani.txt --exclude=tani.png -cf - . | tar -C "$HEDEF.yeni" --no-same-owner -xf -
find "$HEDEF.yeni" ! -type f ! -type d -delete  # yalnız düz dosya ve klasör
chown -R root:root "$HEDEF.yeni"
chmod -R u=rwX,go=rX "$HEDEF.yeni"
find "$HEDEF.yeni" -name '*.sh' -exec chmod 755 {} +
[[ -e $HEDEF ]] && mv "$HEDEF" "$HEDEF.eski"
mv "$HEDEF.yeni" "$HEDEF"
rm -rf "$HEDEF.eski"
# hızlı açılsın diye önceden derlenir; olmazsa da çalışır
/usr/bin/python3 -m compileall -q "$HEDEF" >/dev/null 2>&1 || true
command -v restorecon >/dev/null && restorecon -RF "$HEDEF" 2>/dev/null || true
