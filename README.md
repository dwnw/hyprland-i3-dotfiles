# dwn's Hyprland + i3wm dotfiles

My dotfiles from my laptop: Hyprland is the default session, with the i3wm
config kept around as a fallback. The repo root mirrors `~/.config`.

## Screenshots

| Floating | Tiled |
|---|---|
| ![Floating kitty and cava over the wallpaper](assets/screenshots/floating.png) | ![Tiled btop, pipes and fastfetch](assets/screenshots/tiling.png) |

## Layout

| Path | Contents |
|---|---|
| `hypr/` | Hyprland (`hyprland.lua`), hyprpaper, hyprlock, session scripts |
| `i3/` | i3 config, `theme.py` palette generator, wallpaper/bar scripts |
| `waybar/`, `i3status/`, `bumblebee-status/` | status bars and custom modules |
| `rofi/`, `mako/` | launcher and notifications |
| `btop/`, `nvim/`, `oh-my-posh/`, `kitty/`, `alacritty/`, `cava/`, `fastfetch/` | themed apps |
| `gtk-3.0/`, `gtk-4.0/`, `qt6ct/`, `kdeglobals` | GTK/Qt theming |
| `assets/wallpapers/` | wallpaper collection (installed to `~/.config/wallpapers`) |
| `packages.txt` | required packages |
| `install.sh` | installer |

## Install

I don't usually recommend installers, but here's one anyway:

```sh
./install.sh
```

It backs up any existing configs to `~/.config/backup-<timestamp>/`, copies
the configs over, installs the fonts and wallpapers, rewrites my original
`/home/dwn` paths, and regenerates the palette.

Packages aren't installed automatically — `packages.txt` lists everything you
need, and `install.sh` reports whatever is missing.

Wallpaper and theme shortcuts: `Super+Shift+W` (picker), `Super+Shift+N`
(next), `Super+Shift+T` (re-apply).

