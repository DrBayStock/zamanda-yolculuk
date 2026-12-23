#!/usr/bin/env bash
# Parola isteyen programlar için onay penceresinin yerini yazar (her Linux'ta başka klasörde).
for d in /usr/libexec/kf6 /usr/libexec /usr/lib/kf6 /usr/lib /usr/lib/*-linux-gnu/libexec/kf6 /usr/lib/*-linux-gnu/libexec \
         /usr/lib/polkit-gnome /usr/lib/policykit-1-gnome /usr/lib/mate-polkit /usr/lib/*-linux-gnu/polkit-mate \
         /usr/lib/xfce-polkit /usr/libexec/polkit-gnome /usr/bin; do
    for a in polkit-kde-authentication-agent-1 polkit-gnome-authentication-agent-1 polkit-mate-authentication-agent-1 \
             lxqt-policykit-agent xfce-polkit lxpolkit; do
        [ -x "$d/$a" ] && { echo "$d/$a"; exit 0; }
    done
done
exit 1
