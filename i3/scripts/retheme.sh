#!/usr/bin/env bash
# Re-apply the palette for the wallpaper that is currently displayed.
set -euo pipefail

config_dir="${XDG_CONFIG_HOME:-$HOME/.config}"
exec "$config_dir/hypr/scripts/apply-theme.sh" --current
