#!/usr/bin/env bash
# Pick a wallpaper and apply it with matugen.
set -euo pipefail

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
config_dir="${XDG_CONFIG_HOME:-$HOME/.config}"
theme_dir="$config_dir/i3/theme"
apply="$config_dir/hypr/scripts/apply-theme.sh"

is_wayland() {
    [ -n "${HYPRLAND_INSTANCE_SIGNATURE:-}" ] || [ "${XDG_CURRENT_DESKTOP:-}" = "Hyprland" ]
}

mode_args=()
if [[ "${1:-}" == --dark || "${1:-}" == --light || "${1:-}" == --auto ]]; then
    mode_args=("$1")
    shift
fi

image=${1:-}
if [[ -z "$image" && ${#mode_args[@]} -gt 0 ]]; then
    image="--current"
fi

if [[ -z "$image" ]]; then
    mapfile -t files < <(
        find "$config_dir/wallpapers" "$HOME/Pictures" "$HOME/Downloads" \
            -maxdepth 1 -type f \( -iname '*.png' -o -iname '*.jpg' -o -iname '*.jpeg' \
            -o -iname '*.webp' -o -iname '*.bmp' \) -print 2>/dev/null | sort -u
    )
    if (( ${#files[@]} == 0 )); then
        printf 'wallpaper.sh: no wallpapers found\n' >&2
        exit 1
    fi
    if is_wayland && command -v rofi >/dev/null 2>&1; then
        choice=$(printf '%s\n' "${files[@]}" | \
            rofi -dmenu -i -p 'Wallpaper:' -theme "$config_dir/rofi/wallpaper.rasi") || exit 0
    else
        choice=$(printf '%s\n' "${files[@]}" | "$script_dir/dmenu.sh" -p 'Wallpaper:') || exit 0
    fi
    [[ -n "$choice" ]] || exit 0
    image=$choice
fi

exec "$apply" "${mode_args[@]}" "$image"
