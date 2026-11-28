#!/usr/bin/env bash
# Cycle through the images in one folder and re-theme the desktop.
#
# The folder defaults to ~/.config/wallpapers. Set WALLPAPER_DIR to use
# another one, e.g.:
#   WALLPAPER_DIR=~/Pictures/walls ~/.config/i3/scripts/cycle-wallpaper.sh
set -euo pipefail

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
config_dir="${XDG_CONFIG_HOME:-$HOME/.config}"

# Priority: $WALLPAPER_DIR, then ~/.config/i3/theme/wallpaper-dir,
# then ~/.config/wallpapers.
wallpaper_dir="${WALLPAPER_DIR:-}"
if [[ -z "$wallpaper_dir" && -r "$config_dir/i3/theme/wallpaper-dir" ]]; then
    wallpaper_dir=$(head -n 1 "$config_dir/i3/theme/wallpaper-dir")
fi
if [[ -z "$wallpaper_dir" ]]; then
    wallpaper_dir="$config_dir/wallpapers"
fi

# Allow a leading ~/ in the config file.
if [[ "$wallpaper_dir" == "~/"* ]]; then
    wallpaper_dir="$HOME/${wallpaper_dir#\~/}"
fi

mapfile -t files < <(
    find "$wallpaper_dir" -maxdepth 1 -type f \
        \( -iname '*.png' -o -iname '*.jpg' -o -iname '*.jpeg' \
           -o -iname '*.webp' -o -iname '*.bmp' \) -print 2>/dev/null | sort
)

if (( ${#files[@]} == 0 )); then
    printf 'cycle-wallpaper.sh: no images found in %s\n' "$wallpaper_dir" >&2
    exit 1
fi

current=$("$script_dir/theme.py" --print-displayed 2>/dev/null || true)
current_real=$(readlink -f "$current" 2>/dev/null || true)

next=${files[0]}
if [[ -n "$current_real" ]]; then
    for i in "${!files[@]}"; do
        if [[ "$(readlink -f "${files[$i]}")" == "$current_real" ]]; then
            next=${files[$(((i + 1) % ${#files[@]}))]}
            break
        fi
    done
fi

exec "$script_dir/wallpaper.sh" "$next"
