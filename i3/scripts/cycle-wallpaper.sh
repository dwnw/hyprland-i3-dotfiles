#!/usr/bin/env bash
# Cycle through the images in one folder and re-theme the desktop.
#
# The folder defaults to ~/.config/wallpapers. Set WALLPAPER_DIR to use
# another one, e.g.:
#   WALLPAPER_DIR=~/Pictures/walls ~/.config/i3/scripts/cycle-wallpaper.sh
set -euo pipefail

config_dir="${XDG_CONFIG_HOME:-$HOME/.config}"
cache_dir="${XDG_CACHE_HOME:-$HOME/.cache}/wallpaper-theme"
apply="$config_dir/hypr/scripts/apply-theme.sh"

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

current=""
[[ -f "$cache_dir/current" ]] && current="$(cat "$cache_dir/current")"

next="${files[0]}"
for i in "${!files[@]}"; do
    if [[ "${files[$i]}" == "$current" ]]; then
        next="${files[$(( (i + 1) % ${#files[@]} ))]}"
        break
    fi
done

exec "$apply" "$next"
