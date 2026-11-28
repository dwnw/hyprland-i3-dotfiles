#!/bin/sh
# Themed dmenu.  Use `dmenu.sh --run` for dmenu_run.
#
# The top bar (bar-0) is normally invisible; it is docked for the lifetime of
# dmenu and hidden again afterwards.  dmenu is placed just below the 25px bar.
set -eu

script_dir=$(cd -- "$(dirname -- "$0")" && pwd)
theme_dir="${XDG_CONFIG_HOME:-$HOME/.config}/i3/theme"
if [ -r "$theme_dir/colors.env" ]; then
    # shellcheck disable=SC1091
    . "$theme_dir/colors.env"
fi

BG="${BG:-#1f222d}"
FG="${FG:-#d8dee9}"
ACCENT="${ACCENT:-#81a1c1}"
ON_ACCENT="${ON_ACCENT:-#1f222d}"
FONT="OperatorMonoBook:bold:pixelsize=18"
BAR_ID="bar-0"
BAR_HEIGHT=25
MOVER_PID=""

show_bar() {
    i3-msg "bar mode dock ${BAR_ID}" >/dev/null 2>&1 || true
}

hide_bar() {
    i3-msg "bar mode invisible ${BAR_ID}" >/dev/null 2>&1 || true
}

cleanup() {
    if [ -n "$MOVER_PID" ]; then
        kill "$MOVER_PID" 2>/dev/null || true
    fi
    hide_bar
}

trap 'cleanup' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

show_bar
"$script_dir/dmenu-below-bar.py" "$BAR_HEIGHT" >/dev/null 2>&1 &
MOVER_PID=$!

if [ "${1:-}" = "--run" ]; then
    shift
    dmenu_run -i -nb "$BG" -nf "$FG" -sb "$ACCENT" -sf "$ON_ACCENT" \
        -fn "$FONT" "$@"
else
    dmenu -i -nb "$BG" -nf "$FG" -sb "$ACCENT" -sf "$ON_ACCENT" \
        -fn "$FONT" "$@"
fi
