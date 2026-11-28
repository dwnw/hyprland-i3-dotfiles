#!/usr/bin/env bash
# Ping latency for Waybar.
set -u

host=1.1.1.1

if out=$(ping -n -c 1 -W 1 "$host" 2>/dev/null); then
    ms=$(printf '%s\n' "$out" | sed -n 's/.*time=\([0-9.]*\) *ms.*/\1/p' | head -n1)
    [ -n "$ms" ] || ms=0
    ms=$(awk -v v="$ms" 'BEGIN { printf "%.0f", v }')

    class=""
    if awk -v v="$ms" 'BEGIN { exit !(v >= 250) }'; then
        class="critical"
    elif awk -v v="$ms" 'BEGIN { exit !(v >= 100) }'; then
        class="warning"
    fi

    printf '{"text":"%sms","class":"%s","tooltip":"ping %s: %sms"}\n' \
        "$ms" "$class" "$host" "$ms"
else
    printf '{"text":"timeout","class":"critical","tooltip":"ping %s failed"}\n' "$host"
fi
