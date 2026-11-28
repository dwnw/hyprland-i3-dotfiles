#!/bin/sh


case "$1" in
    lock)
        wallpaper="$(cat "${XDG_CACHE_HOME:-$HOME/.cache}/wallpaper-theme/current" 2>/dev/null || true)"
        [ -f "$wallpaper" ] || wallpaper="$HOME/.config/wallpapers/tower-nord.png"
        i3lock -i "$wallpaper"
        ;;
    logout)
        i3-msg exit
        ;;
    suspend)
        systemctl suspend
        ;;
    hibernate)
        systemctl hibernate
        ;;
    reboot)
        systemctl reboot
        ;;
    shutdown)
        systemctl poweroff
        ;;
    *)
        echo "Usage: $0 {lock|logout|suspend|hibernate|reboot|shutdown}"
        exit 2
esac

exit 0
