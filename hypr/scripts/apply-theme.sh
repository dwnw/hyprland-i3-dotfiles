#!/usr/bin/env bash
# Set the wallpaper and regenerate the palette with matugen.
set -euo pipefail

CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}"
CACHE_DIR="${XDG_CACHE_HOME:-$HOME/.cache}/wallpaper-theme"
STATE_IMAGE="$CACHE_DIR/current"
STATE_DISPLAY="$CACHE_DIR/displayed"
STATE_MODE="$CACHE_DIR/mode"
HYPRPAPER_CONF="$CONFIG_DIR/hypr/hyprpaper.conf"
MATUGEN_CONF="$CONFIG_DIR/matugen/config.toml"
MATUGEN_SCHEME="${MATUGEN_SCHEME:-scheme-tonal-spot}"
MATUGEN_PREFER="${MATUGEN_PREFER:-saturation}"

no_reload=0
mode=""
image=""
while (( $# )); do
    case "$1" in
        --no-reload) no_reload=1 ;;
        --dark|--light|--auto) mode="${1#--}" ;;
        --current) image="--current" ;;
        *) image="$1" ;;
    esac
    shift
done

is_wayland() {
    [[ -n "${HYPRLAND_INSTANCE_SIGNATURE:-}" ]]
}

mkdir -p "$CACHE_DIR" "$CONFIG_DIR/wallpapers"

if [[ -z "$mode" ]]; then
    if [[ -f "$STATE_MODE" ]]; then
        mode="$(cat "$STATE_MODE")"
    else
        mode="dark"
    fi
else
    printf '%s\n' "$mode" > "$STATE_MODE"
fi

case "$mode" in
    light) mat_mode="light" ;;
    auto)  mat_mode="smart" ;;
    *)     mode="dark"; mat_mode="dark" ;;
esac

if [[ -z "$image" || "$image" == "--current" ]]; then
    image=""
    if [[ -f "$STATE_IMAGE" ]]; then
        image="$(cat "$STATE_IMAGE")"
    elif [[ -f "$CONFIG_DIR/wallpapers/current" ]]; then
        image="$(cat "$CONFIG_DIR/wallpapers/current")"
    elif [[ -f "$HOME/.fehbg" ]]; then
        image=$(sed -n "s/.*--bg-fill '\(.*\)'.*/\1/p" "$HOME/.fehbg" | head -n1)
    fi
fi

if [[ -z "$image" || ! -f "$image" ]]; then
    echo "apply-theme: no such wallpaper: ${image:-<none>}" >&2
    exit 1
fi

image="$(readlink -f "$image")"

if is_wayland && command -v hyprctl >/dev/null 2>&1; then
    if ! pgrep -x hyprpaper >/dev/null 2>&1; then
        hyprpaper >/dev/null 2>&1 &
        sleep 0.5
    fi

    hyprctl hyprpaper preload "$image" >/dev/null 2>&1 || true

    {
        echo "# Written by apply-theme.sh - do not edit."
        echo "preload = $image"
        echo "wallpaper = , $image"
        echo "splash = false"
        echo "ipc = on"
    } > "$HYPRPAPER_CONF"

    mapfile -t monitors < <(
        hyprctl -j monitors 2>/dev/null |
            python3 -c 'import json,sys; [print(m["name"]) for m in json.load(sys.stdin)]' 2>/dev/null ||
            true
    )
    for mon in "${monitors[@]}"; do
        hyprctl hyprpaper wallpaper "$mon,$image" >/dev/null 2>&1 || true
    done
elif [[ -n "${DISPLAY:-}" ]] && command -v feh >/dev/null 2>&1; then
    feh --bg-fill "$image"
fi

printf '%s\n' "$image" > "$STATE_IMAGE"
printf '%s\n' "$image" > "$STATE_DISPLAY"
printf '%s\n' "$image" > "$CONFIG_DIR/wallpapers/current"

if command -v gsettings >/dev/null 2>&1; then
    if [[ "$mode" == "light" ]]; then
        gsettings set org.gnome.desktop.interface color-scheme 'prefer-light' 2>/dev/null || true
    else
        gsettings set org.gnome.desktop.interface color-scheme 'prefer-dark' 2>/dev/null || true
    fi
fi

if ! command -v matugen >/dev/null 2>&1; then
    if [[ -x "$HOME/.local/bin/matugen" ]]; then
        PATH="$HOME/.local/bin:$PATH"
    else
        echo "apply-theme: matugen is not installed" >&2
        exit 1
    fi
fi
if [[ ! -f "$MATUGEN_CONF" ]]; then
    echo "apply-theme: missing $MATUGEN_CONF" >&2
    exit 1
fi

mkdir -p "${XDG_DATA_HOME:-$HOME/.local/share}/color-schemes"
matugen image "$image" -m "$mat_mode" -t "$MATUGEN_SCHEME" \
    --prefer "$MATUGEN_PREFER" -q -c "$MATUGEN_CONF"

# oh-my-posh uses Go template syntax, so its colours are patched separately.
if [[ -f "$CONFIG_DIR/hypr/scripts/render-oh-my-posh.py" ]]; then
    python3 "$CONFIG_DIR/hypr/scripts/render-oh-my-posh.py" >/dev/null 2>&1 || true
fi

# i3 bar colours cannot reference variables, so update its marked blocks.
if [[ -f "$CONFIG_DIR/i3/config" && -f "$CONFIG_DIR/i3/scripts/write-i3-bar-colors.py" ]]; then
    python3 "$CONFIG_DIR/i3/scripts/write-i3-bar-colors.py" >/dev/null 2>&1 || true
fi

if (( no_reload )); then
    exit 0
fi

if is_wayland; then
    hyprctl reload >/dev/null 2>&1 || true
    pkill -USR2 -x waybar >/dev/null 2>&1 || true
    pkill -USR1 -x kitty >/dev/null 2>&1 || true
    pkill -USR2 -x btop >/dev/null 2>&1 || true
    command -v dunstctl >/dev/null 2>&1 && dunstctl reload >/dev/null 2>&1 || true
    pkill -USR1 -x kitty >/dev/null 2>&1 || true
    for pid in $(pgrep -x nvim 2>/dev/null || true); do
        cmdline=$(tr '\0' ' ' < "/proc/$pid/cmdline" 2>/dev/null || true)
        case "$cmdline" in *"--clean"*|*"-u NONE"*|*"-u none"*) continue ;; esac
        kill -USR1 "$pid" 2>/dev/null || true
    done
else
    if command -v i3-msg >/dev/null 2>&1 && pgrep -x i3 >/dev/null 2>&1; then
        i3-msg restart >/dev/null 2>&1 || i3-msg reload >/dev/null 2>&1 || true
    fi
fi

printf 'Applied wallpaper: %s (%s)\n' "$image" "$mode"
