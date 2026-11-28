#!/usr/bin/env bash
# Copy this config into $HOME and regenerate the palette.
set -euo pipefail

repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
config=${XDG_CONFIG_HOME:-$HOME/.config}
data=${XDG_DATA_HOME:-$HOME/.local/share}

dirs=(hypr i3 waybar rofi mako i3status bumblebee-status btop nvim oh-my-posh
      kitty alacritty cava fastfetch gtk-3.0 gtk-4.0 qt6ct)
files=(kdeglobals katerc dolphinrc)

# ---------------------------------------------------------------- packages
missing=()
while read -r pkg; do
    [[ -z $pkg || $pkg == \#* ]] && continue
    pacman -Q "$pkg" >/dev/null 2>&1 || missing+=("$pkg")
done < "$repo/packages.txt"
if ((${#missing[@]})); then
    echo "Missing packages:"
    printf '  %s\n' "${missing[@]}"
    echo "Install them with pacman/yay before starting the session."
fi

# ------------------------------------------------------------------ config
backup=$config/backup-$(date +%Y%m%d-%H%M%S)
mkdir -p "$backup" "$config"
for item in "${dirs[@]}" "${files[@]}"; do
    [[ -e $config/$item ]] && mv "$config/$item" "$backup/"
done
for item in "${dirs[@]}" "${files[@]}"; do
    cp -a "$repo/$item" "$config/"
done

# Point the copied files at this machine's home directory.
targets=()
for item in "${dirs[@]}" "${files[@]}"; do
    targets+=("$config/$item")
done
if [[ $HOME != /home/dwn ]]; then
    replacement=${HOME//\\/\\\\}
    replacement=${replacement//|/\\|}
    replacement=${replacement//&/\\&}
    grep -rlZ -F -- '/home/dwn' "${targets[@]}" \
        | xargs -0 -r sed -i "s|/home/dwn|$replacement|g"
fi

# ------------------------------------------------------------------ assets
mkdir -p "$config/wallpapers" "$data/fonts"
cp -an "$repo/assets/wallpapers/." "$config/wallpapers/"
cp -a "$repo/assets/fonts/inter" "$data/fonts/"
command -v fc-cache >/dev/null && fc-cache -f >/dev/null 2>&1 || true

# ------------------------------------------------------- wallpaper + theme
img=$(sed -n 's/^wallpaper = .*, //p' "$config/hypr/hyprpaper.conf" 2>/dev/null | head -n1)
if [[ -n $img && -f $img ]]; then
    printf '#!/bin/sh\nfeh --no-fehbg --bg-fill %q\n' "$img" > "$HOME/.fehbg"
    chmod +x "$HOME/.fehbg"
    "$config/i3/scripts/theme.py" "$img" --quiet || true
fi

# ------------------------------------------------------------- shell alias
if [[ -f $HOME/.zshrc ]] && ! grep -q 'pipes-theme.sh' "$HOME/.zshrc"; then
    printf "\nalias pipes='%s'\n" "$config/i3/scripts/pipes-theme.sh" >> "$HOME/.zshrc"
fi

echo "Config installed. Previous files: $backup"
echo "Log out and start Hyprland, or run 'startx' for the i3 fallback."
