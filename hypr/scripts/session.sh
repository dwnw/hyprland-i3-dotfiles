#!/usr/bin/env bash
# Session actions for Hyprland (lock, logout, suspend, reboot, shutdown).
set -u

case "${1:-}" in
    lock)
        if command -v hyprlock >/dev/null 2>&1; then
            exec hyprlock
        else
            exec loginctl lock-session
        fi
        ;;
    logout)
        exec hyprctl dispatch 'hl.dsp.exit()'
        ;;
    suspend)
        exec systemctl suspend
        ;;
    hibernate)
        exec systemctl hibernate
        ;;
    reboot)
        exec systemctl reboot
        ;;
    shutdown)
        exec systemctl poweroff
        ;;
    *)
        echo "Usage: $0 {lock|logout|suspend|hibernate|reboot|shutdown}" >&2
        exit 2
        ;;
esac
