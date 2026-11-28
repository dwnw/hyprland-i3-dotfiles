#!/usr/bin/env bash
# Wallpaper-themed pipes.sh launcher.
#
# The local pipes-theme-impl.sh copy emits truecolor escapes built from the
# generated color0-color7 values, so the pipe colors follow the wallpaper.
set -euo pipefail

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
exec "$script_dir/pipes-theme-impl.sh" \
    -p "${PIPES_P:-3}" \
    -t 0 -t 1 -t 2 \
    -c 4 -c 5 -c 6 -c 3 \
    "$@"
