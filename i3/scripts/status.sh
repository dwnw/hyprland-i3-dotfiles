#!/bin/sh
# Run i3status with the wallpaper-derived colour values.
set -eu

theme_dir="${XDG_CONFIG_HOME:-$HOME/.config}/i3/theme"
src="${XDG_CONFIG_HOME:-$HOME/.config}/i3status/config"
cache_dir="${XDG_CACHE_HOME:-$HOME/.cache}/wallpaper-theme"
dst="$cache_dir/i3status.conf"

script_dir=$(cd -- "$(dirname -- "$0")" && pwd)

if [ -r "$theme_dir/colors.env" ]; then
    # shellcheck disable=SC1091
    . "$theme_dir/colors.env"
fi

GOOD="${GOOD:-#8fbcbb}"
WARNING="${WARNING:-#ebcb8b}"
URGENT="${URGENT:-#bf616a}"

mkdir -p "$cache_dir"
awk -v good="$GOOD" -v degraded="$WARNING" -v bad="$URGENT" '
    /^[[:space:]]*color_good[[:space:]]*=/ {
        printf "        color_good = \"%s\"\n", good; next
    }
    /^[[:space:]]*color_degraded[[:space:]]*=/ {
        printf "        color_degraded = \"%s\"\n", degraded; next
    }
    /^[[:space:]]*color_bad[[:space:]]*=/ {
        printf "        color_bad = \"%s\"\n", bad; next
    }
    { print }
' "$src" > "$dst"

exec "$script_dir/topbar-status.py" "$dst"
