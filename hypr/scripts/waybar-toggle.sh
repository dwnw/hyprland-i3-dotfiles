#!/bin/sh
# Toggle the Waybar visibility (i3: $mod+b / $mod+i).
set -u

if pgrep -x waybar >/dev/null 2>&1; then
    pkill -USR1 -x waybar 2>/dev/null || true
else
    waybar >/dev/null 2>&1 &
fi
