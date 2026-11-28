#!/usr/bin/env bash
# Hyprland session startup: wallpaper, bar, notifications, polkit agent.
set -u

# Make the Wayland environment visible to the systemd user manager / D-Bus.
dbus-update-activation-environment --systemd WAYLAND_DISPLAY XDG_CURRENT_DESKTOP HYPRLAND_INSTANCE_SIGNATURE >/dev/null 2>&1 || true
systemctl --user import-environment WAYLAND_DISPLAY XDG_CURRENT_DESKTOP HYPRLAND_INSTANCE_SIGNATURE >/dev/null 2>&1 || true

# Regenerate the wallpaper palette and all generated theme files.
"$HOME/.config/i3/scripts/theme.py" --quiet >/dev/null 2>&1 || true

mkdir -p "$HOME/Pictures"

# Wallpaper daemon: reads ~/.config/hypr/hyprpaper.conf.
if ! pgrep -x hyprpaper >/dev/null 2>&1; then
    hyprpaper >/dev/null 2>&1 &
fi
sleep 0.2
img=$(sed -n 's/^wallpaper = .*, //p' "$HOME/.config/hypr/hyprpaper.conf" 2>/dev/null | head -n1)
if [ -n "${img:-}" ] && [ -f "$img" ]; then
    hyprctl hyprpaper preload "$img" >/dev/null 2>&1 || true
    hyprctl hyprpaper wallpaper ",$img" >/dev/null 2>&1 || true
fi

# Status bar.
if ! pgrep -x waybar >/dev/null 2>&1; then
    waybar >/dev/null 2>&1 &
fi

# Notification daemon.
if ! pgrep -x mako >/dev/null 2>&1; then
    mako >/dev/null 2>&1 &
fi

# Authentication agent.
systemctl --user start hyprpolkitagent >/dev/null 2>&1 || {
    /usr/lib/hyprpolkitagent/hyprpolkitagent >/dev/null 2>&1 &
}
