#!/usr/bin/env bash
# Hyprland session startup: wallpaper, bar, notifications, polkit agent.
set -u

# Make the Wayland environment visible to the systemd user manager / D-Bus.
dbus-update-activation-environment --systemd WAYLAND_DISPLAY XDG_CURRENT_DESKTOP HYPRLAND_INSTANCE_SIGNATURE >/dev/null 2>&1 || true
systemctl --user import-environment WAYLAND_DISPLAY XDG_CURRENT_DESKTOP HYPRLAND_INSTANCE_SIGNATURE >/dev/null 2>&1 || true

# Wallpaper + palette (matugen); --no-reload because nothing is running yet.
"$HOME/.config/hypr/scripts/apply-theme.sh" --current --no-reload >/dev/null 2>&1 || true

mkdir -p "$HOME/Pictures"

# Status bar.
if ! pgrep -x waybar >/dev/null 2>&1; then
    waybar >/dev/null 2>&1 &
fi

# Notification daemon.
if ! pgrep -x dunst >/dev/null 2>&1; then
    dunst >/dev/null 2>&1 &
fi

# Authentication agent.
systemctl --user start hyprpolkitagent >/dev/null 2>&1 || {
    /usr/lib/hyprpolkitagent/hyprpolkitagent >/dev/null 2>&1 &
}
