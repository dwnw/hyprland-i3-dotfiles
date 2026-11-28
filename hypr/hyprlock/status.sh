#!/bin/sh
# Small status line for hyprlock (battery state).
for bat in /sys/class/power_supply/BAT*; do
    [ -r "$bat/capacity" ] || continue
    capacity=$(cat "$bat/capacity")
    status=$(cat "$bat/status")
    printf '%s%% %s\n' "$capacity" "$status"
    break
done
