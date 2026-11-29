#!/bin/sh
# Start the fading compositor if it is not already running.
if ! pgrep -x picom >/dev/null 2>&1; then
    exec picom --config "${XDG_CONFIG_HOME:-$HOME/.config}/i3/picom.conf" --daemon
fi
