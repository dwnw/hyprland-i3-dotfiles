#!/usr/bin/env bash
# Copy this config into $HOME and regenerate the palette.
set -euo pipefail

repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
config=${XDG_CONFIG_HOME:-$HOME/.config}
data=${XDG_DATA_HOME:-$HOME/.local/share}

dirs=(hypr i3 waybar rofi i3status bumblebee-status btop nvim oh-my-posh
      kitty alacritty cava fastfetch gtk-3.0 gtk-4.0 qt6ct matugen dunst)
files=(kdeglobals katerc dolphinrc)

# ---------------------------------------------------------------- packages
missing=()
while read -r pkg; do
    [[ -z $pkg || $pkg == \#* ]] && continue
    pacman -Q "$pkg" >/dev/null 2>&1 && continue
    command -v "$pkg" >/dev/null 2>&1 && continue
    missing+=("$pkg")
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
mkdir -p "$data/color-schemes"
img=$(sed -n 's/^wallpaper = .*, //p' "$config/hypr/hyprpaper.conf" 2>/dev/null | head -n1)
if [[ -n $img && -f $img ]]; then
    printf '#!/bin/sh\nfeh --no-fehbg --bg-fill %q\n' "$img" > "$HOME/.fehbg"
    chmod +x "$HOME/.fehbg"
    "$config/hypr/scripts/apply-theme.sh" "$img" --no-reload || true
fi

# ------------------------------------------------------------- shell alias
touch "$HOME/.zshrc"
if [[ -f $HOME/.zshrc ]] && ! grep -q 'pipes-theme.sh' "$HOME/.zshrc"; then
    printf "\nalias pipes='%s'\n" "$config/i3/scripts/pipes-theme.sh" >> "$HOME/.zshrc"
fi
if [[ -f $HOME/.zshrc ]] && ! grep -q 'zsh-colors.zsh' "$HOME/.zshrc"; then
    printf '\n[[ -r "%s" ]] && source "%s"\n' \
        "$HOME/.cache/wallpaper-theme/zsh-colors.zsh" \
        "$HOME/.cache/wallpaper-theme/zsh-colors.zsh" >> "$HOME/.zshrc"
fi

echo "Config installed. Previous files: $backup"
echo "Log out and start Hyprland, or run 'startx' for the i3 fallback."
