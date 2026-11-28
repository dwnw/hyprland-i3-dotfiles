#!/usr/bin/env bash
# Re-generate the palette from the current wallpaper and apply it to i3,
# the bars, alacritty, picom, btop and the other themed apps.
set -euo pipefail

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
image=$("$script_dir/theme.py" --print-displayed 2>/dev/null || true)

if [[ -z "$image" || ! -f "$image" ]]; then
    printf 'retheme.sh: could not determine the current wallpaper; set one with wallpaper.sh\n' >&2
    exit 1
fi

exec "$script_dir/wallpaper.sh" "$image"
