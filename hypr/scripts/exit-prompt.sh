#!/usr/bin/env bash
# Small confirmation dialog for SUPER+SHIFT+E (i3 used i3-nagbar).
set -u

choice=$(printf 'No\nYes\n' | rofi -dmenu -i -p 'Exit Hyprland?' \
    -theme "$HOME/.config/rofi/wallpaper.rasi" 2>/dev/null)

if [ "${choice:-}" = "Yes" ]; then
    hyprctl dispatch 'hl.dsp.exit()'
fi
