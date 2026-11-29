# dwn's Hyprland + i3wm dotfiles

My dotfiles from my laptop: Hyprland is the default session, with the i3wm
config kept around as a fallback. The repo root mirrors `~/.config`.

## Screenshots

| Floating | Tiled |
|---|---|
| ![Floating kitty and cava over the wallpaper](assets/screenshots/floating.png) | ![Tiled btop, pipes and fastfetch](assets/screenshots/tiling.png) |

i3 fallback:

| Floating | Tiled |
|---|---|
| ![i3 with a floating kitty and cava](assets/screenshots/i3_floating.png) | ![i3 with btop, clock, pipes, matrix and a terminal](assets/screenshots/i3_tiling.png) |

## Layout

| Path | Contents |
|---|---|
| `hypr/` | Hyprland (`hyprland.lua`), hyprpaper, hyprlock, session scripts |
| `i3/` | i3 config, wallpaper/bar scripts |
| `waybar/`, `i3status/`, `bumblebee-status/` | status bars and custom modules |
| `rofi/`, `dunst/` | launcher and notifications |
| `btop/`, `nvim/`, `oh-my-posh/`, `kitty/`, `alacritty/`, `cava/`, `fastfetch/` | themed apps |
| `gtk-3.0/`, `gtk-4.0/`, `qt6ct/`, `kdeglobals` | GTK/Qt theming |
| `matugen/` | palette generator config and templates |
| `assets/wallpapers/` | wallpaper collection (installed to `~/.config/wallpapers`) |
| `packages.txt` | required packages |
| `install.sh` | installer |

## Keybinds

`Super` is the Windows key.

| Action | Keybind |
|---|---|
| Terminal | `Super+Q` / `Super+Return` |
| File manager | `Super+Shift+Return` |
| Launcher | `Super+D` |
| Close window | `Super+C` |
| Fullscreen | `Super+F` |
| Float + center | `Super+V` |
| Focus tiled/floating | `Super+Space` |
| Focus window | `Super+arrows` |
| System menu | `Super+0` (k l u h r s) |
| Lock | `Super+L` |
| Bar toggle | `Super+B` / `Super+I` | `Super+B` / `Super+I` |
| Screenshot | `Super+Print` save + clipboard |
| Wallpaper | `Super+Shift+W` picker, `+N` next, `+T` re-theme |
| Reload | `Super+Shift+R` |

## Install

I don't recommend using installers, but here's one anyway:

```sh
./install.sh
```

It backs up any existing configs to `~/.config/backup-<timestamp>/`, copies
the configs over, installs the fonts and wallpapers, rewrites my original
`/home/dwn` paths, and regenerates the palette.

Packages aren't installed automatically `packages.txt` lists everything you
need, and `install.sh` reports whatever is missing.
