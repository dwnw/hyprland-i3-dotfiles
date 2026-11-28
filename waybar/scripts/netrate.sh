#!/usr/bin/env bash
# Network throughput for Waybar.
set -u

state_dir="${XDG_RUNTIME_DIR:-/tmp}"
state="$state_dir/waybar-netrate.state"

iface=$(ip route show default 2>/dev/null | awk '/default/ { print $5; exit }')
[ -n "${iface:-}" ] || iface=$(awk '$2 == "00000000" { print $1; exit }' /proc/net/route 2>/dev/null)

if [ -z "${iface:-}" ]; then
    printf '{"text":"offline","class":"critical"}\n'
    exit 0
fi

read -r rx tx < <(awk -v i="$iface:" '$1 == i { print $2, $10 }' /proc/net/dev)
[ -n "${rx:-}" ] || rx=0
[ -n "${tx:-}" ] || tx=0

now=$(date +%s)
last_now=0
last_rx=$rx
last_tx=$tx
if [ -r "$state" ]; then
    read -r last_now last_rx last_tx < "$state" 2>/dev/null || true
fi
printf '%s %s %s\n' "$now" "$rx" "$tx" > "$state" 2>/dev/null || true

dt=$((now - last_now))
[ "$dt" -gt 0 ] || dt=1
drx=$((rx - last_rx))
dtx=$((tx - last_tx))
[ "$drx" -ge 0 ] || drx=0
[ "$dtx" -ge 0 ] || dtx=0

human() {
    awk -v b="$1" 'BEGIN {
        split("B KB MB GB TB", u, " ")
        i = 1
        while (b >= 1024 && i < 5) { b /= 1024; i++ }
        if (i == 1)
            printf "%dB", b
        else
            printf "%.0f%s", b, u[i]
    }'
}

rx_s=$((drx / dt))
tx_s=$((dtx / dt))
rx_h=$(human "$rx_s")
tx_h=$(human "$tx_s")

rx_col="#5ede9e"
tx_col="#ca6892"
theme="$HOME/.config/i3/theme/colors.env"
if [ -r "$theme" ]; then
    # shellcheck disable=SC1090
    . "$theme"
    rx_col="${GOOD:-$rx_col}"
    tx_col="${ACCENT_ALT:-$tx_col}"
fi

printf '{"text":"<span foreground=\\"%s\\">\uf063 %s</span> <span foreground=\\"%s\\">\uf062 %s</span>","tooltip":"%s: %s/s down, %s/s up"}\n' \
    "$rx_col" "$rx_h" "$tx_col" "$tx_h" "$iface" "$rx_h" "$tx_h"
