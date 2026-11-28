#!/usr/bin/env bash
# Set a wallpaper, derive its colour scheme, and reload the desktop.
# Works under i3 (feh + i3-msg) and Hyprland (hyprpaper + hyprctl + waybar).
set -euo pipefail

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
theme_dir="${XDG_CONFIG_HOME:-$HOME/.config}/i3/theme"

is_wayland() {
    [ -n "${HYPRLAND_INSTANCE_SIGNATURE:-}" ] || [ "${XDG_CURRENT_DESKTOP:-}" = "Hyprland" ]
}

# Optional first argument: a mode (--dark/--light/--auto) to persist.
mode_changed=0
if [[ "${1:-}" == --dark || "${1:-}" == --light || "${1:-}" == --auto ]]; then
    mode=${1#--}
    mkdir -p "$theme_dir"
    printf '%s\n' "$mode" > "$theme_dir/mode"
    mode_changed=1
    shift
fi

image=${1:-}
# Switching only the mode should re-theme the wallpaper currently on screen,
# not the last one whose palette was applied, and should not open the picker.
if [[ -z "$image" && "$mode_changed" -eq 1 ]]; then
    image=$("$script_dir/theme.py" --print-displayed 2>/dev/null || true)
fi

if [[ -z "$image" ]]; then
    mapfile -t files < <(
        find "${XDG_CONFIG_HOME:-$HOME/.config}/wallpapers" "$HOME/Pictures" "$HOME/Downloads" \
            -maxdepth 1 -type f \( -iname '*.png' -o -iname '*.jpg' -o -iname '*.jpeg' \
            -o -iname '*.webp' -o -iname '*.bmp' \) -print 2>/dev/null | sort -u
    )
    if (( ${#files[@]} == 0 )); then
        printf 'wallpaper.sh: no wallpapers found\n' >&2
        exit 1
    fi
    if is_wayland && command -v rofi >/dev/null 2>&1; then
        choice=$(printf '%s\n' "${files[@]}" | \
            rofi -dmenu -i -p 'Wallpaper:' -theme "$HOME/.config/rofi/wallpaper.rasi") || exit 0
    else
        choice=$(printf '%s\n' "${files[@]}" | "$script_dir/dmenu.sh" -p 'Wallpaper:') || exit 0
    fi
    [[ -n "$choice" ]] || exit 0
    image=$choice
fi

if [[ ! -f "$image" ]]; then
    printf 'wallpaper.sh: no such file: %s\n' "$image" >&2
    exit 1
fi

# Apply the wallpaper. Hyprland uses hyprpaper; i3 keeps using feh, which also
# rewrites ~/.fehbg so the choice survives a reboot.
if is_wayland; then
    if command -v hyprctl >/dev/null 2>&1 && pgrep -x hyprpaper >/dev/null 2>&1; then
        hyprctl hyprpaper unload all >/dev/null 2>&1 || true
        hyprctl hyprpaper preload "$image" >/dev/null 2>&1 || true
        hyprctl hyprpaper wallpaper ",$image" >/dev/null 2>&1 || true
    fi
else
    feh --bg-fill "$image"
fi

"$script_dir/theme.py" "$image"

if is_wayland; then
    # Reload Hyprland colours plus the Wayland consumers of the palette.
    hyprctl reload >/dev/null 2>&1 || true
    pkill -USR2 -x waybar >/dev/null 2>&1 || true
    makoctl reload >/dev/null 2>&1 || true
else
    # Restart i3 in place rather than reloading: a reload re-reads the bar colours
    # but does not restart i3status/bumblebee-status or re-run exec_always, which
    # would leave the status text and picom shadow on the previous palette.
    if command -v i3-msg >/dev/null 2>&1; then
        i3-msg restart >/dev/null 2>&1 || i3-msg reload >/dev/null 2>&1 || true
    fi
fi
