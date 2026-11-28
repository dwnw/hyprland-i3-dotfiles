#!/usr/bin/env python3
"""
Generate a wallpaper-adaptive colour scheme for the whole i3 desktop.

It samples the current wallpaper with ffmpeg, extracts a small palette with
k-means, and writes the colour files used by:

  * i3 (bar + window borders)     ~/.config/i3/theme/colors.conf
  * i3status (via status.sh)      ~/.config/i3/theme/colors.env
  * dmenu                         ~/.config/i3/theme/colors.env
  * alacritty                     ~/.config/alacritty/theme.toml
  * bumblebee-status              ~/.config/bumblebee-status/themes/wallpaper.json
  * Neovim                        ~/.config/nvim/colors/wallpaper.lua
  * picom                         ~/.config/i3/theme/picom.conf
  * Hyprland                      ~/.config/hypr/colors.lua + hyprpaper.conf
  * Waybar                        ~/.config/waybar/colors.css
  * rofi                          ~/.config/rofi/wallpaper.rasi
  * mako                          ~/.config/mako/config
  * hyprlock                      ~/.config/hypr/hyprlock.conf
  * Firefox userChrome            <profile>/chrome/theme.css
  * pywal-aware apps              ~/.cache/wal/colors.json + colors.sh

Usage:
    theme.py [IMAGE] [--mode dark|light|auto] [--quiet]

If IMAGE is omitted the current wallpaper is taken from
~/.cache/wallpaper-theme/current or ~/.fehbg.
"""

from __future__ import annotations

import argparse
import colorsys
import json
import math
import os
import random
import re
import shlex
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

HOME = Path(os.path.expanduser("~"))
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config"))
CACHE = Path(os.environ.get("XDG_CACHE_HOME", HOME / ".cache"))

I3_THEME = CONFIG / "i3" / "theme"
ALACRITTY_THEME = CONFIG / "alacritty" / "theme.toml"
KITTY_THEME = CONFIG / "kitty" / "theme.conf"
BUMBLEBEE_THEME = CONFIG / "bumblebee-status" / "themes" / "wallpaper.json"
BTOP_THEME = CONFIG / "btop" / "themes" / "wallpaper.theme"
NVIM_COLORSCHEME = CONFIG / "nvim" / "colors" / "wallpaper.lua"
WAL_DIR = CACHE / "wal"
STATE_DIR = CACHE / "wallpaper-theme"
STATE_FILE = STATE_DIR / "current"

HYPR_DIR = CONFIG / "hypr"
HYPR_COLORS = HYPR_DIR / "colors.lua"
HYPRPAPER_CONF = HYPR_DIR / "hyprpaper.conf"
HYPRLOCK_CONF = HYPR_DIR / "hyprlock.conf"
HYPRLOCK_COLORS = HYPR_DIR / "hyprlock" / "colors.conf"
HYPR_WALLUST = HYPR_DIR / "wallust" / "wallust-hyprland.conf"
HYPR_EFFECTS_DIR = HYPR_DIR / "wallpaper_effects"
WAYBAR_DIR = CONFIG / "waybar"
WAYBAR_COLORS = WAYBAR_DIR / "colors.css"
ROFI_THEME = CONFIG / "rofi" / "wallpaper.rasi"
MAKO_CONFIG = CONFIG / "mako" / "config"
OMP_THEME = CONFIG / "oh-my-posh" / "theme.json"
DATA_HOME = Path(os.environ.get("XDG_DATA_HOME", HOME / ".local" / "share"))
KDE_COLORSCHEME = DATA_HOME / "color-schemes" / "WallpaperDark.colors"

# Average wallpaper luminance above which a "light" scheme is used.
BRIGHT_THRESHOLD = 0.55


# ---------------------------------------------------------------------------
# colour helpers
# ---------------------------------------------------------------------------

def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def rgb_to_hsl(rgb: tuple[int, int, int]) -> tuple[float, float, float]:
    h, l, s = colorsys.rgb_to_hls(*(c / 255.0 for c in rgb))
    return h * 360.0, s, l


def hsl_to_rgb(h: float, s: float, l: float) -> tuple[int, int, int]:
    r, g, b = colorsys.hls_to_rgb((h % 360.0) / 360.0, clamp(l, 0, 1), clamp(s, 0, 1))
    return (round(r * 255), round(g * 255), round(b * 255))


def hsl_hex(h: float, s: float, l: float) -> str:
    return rgb_hex(hsl_to_rgb(h, s, l))


def rgb_hex(rgb: tuple[int, int, int]) -> str:
    return "#{:02x}{:02x}{:02x}".format(*(clamp(int(round(c)), 0, 255) for c in rgb))


def srgb_channel(c: float) -> float:
    c /= 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminance(rgb: tuple[int, int, int]) -> float:
    r, g, b = (srgb_channel(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: tuple[int, int, int], b: tuple[int, int, int]) -> float:
    la, lb = luminance(a), luminance(b)
    if la < lb:
        la, lb = lb, la
    return (la + 0.05) / (lb + 0.05)


def readable_on(rgb: tuple[int, int, int]) -> str:
    dark = (16, 20, 28)
    light = (255, 255, 255)
    return rgb_hex(light if contrast(rgb, light) >= contrast(rgb, dark) else dark)


def hue_delta(a: float, b: float) -> float:
    """Signed shortest angular distance from b to a (-180..180)."""
    return (a - b + 180.0) % 360.0 - 180.0


def circular_mean(pairs: list[tuple[float, float]]) -> float | None:
    if not pairs:
        return None
    x = sum(w * math.cos(math.radians(h)) for h, w in pairs)
    y = sum(w * math.sin(math.radians(h)) for h, w in pairs)
    if abs(x) < 1e-9 and abs(y) < 1e-9:
        return None
    return math.degrees(math.atan2(y, x)) % 360.0


# ---------------------------------------------------------------------------
# palette extraction
# ---------------------------------------------------------------------------

@dataclass
class Swatch:
    rgb: tuple[int, int, int]
    weight: float

    @property
    def hsl(self) -> tuple[float, float, float]:
        return rgb_to_hsl(self.rgb)

    @property
    def h(self) -> float:
        return self.hsl[0]

    @property
    def s(self) -> float:
        return self.hsl[1]

    @property
    def l(self) -> float:
        return self.hsl[2]


def run_ffmpeg(image: Path, size: int) -> bytes:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        sys.exit("theme.py: ffmpeg is required to sample the wallpaper")
    cmd = [
        ffmpeg, "-v", "error", "-i", str(image),
        "-vf", f"scale={size}:{size}:force_original_aspect_ratio=decrease",
        "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
    ]
    try:
        return subprocess.check_output(cmd, stderr=subprocess.PIPE)
    except subprocess.CalledProcessError as exc:
        msg = exc.stderr.decode("utf-8", "replace").strip()
        sys.exit(f"theme.py: cannot read {image}: {msg}")


def load_pixels(image: Path, size: int) -> list[tuple[int, int, int]]:
    raw = run_ffmpeg(image, size)
    if len(raw) < 3:
        sys.exit(f"theme.py: no pixels decoded from {image}")
    return [tuple(raw[i:i + 3]) for i in range(0, len(raw) - 2, 3)]  # type: ignore[misc]


def sqdist(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2


def kmeans(pixels: list[tuple[int, int, int]], k: int = 10, iterations: int = 16) -> list[Swatch]:
    """Small deterministic k-means++ implementation (stdlib only)."""
    rnd = random.Random(0xC0FFEE)
    points = [(float(r), float(g), float(b)) for r, g, b in pixels]

    unique = list(dict.fromkeys(points))
    if len(unique) <= k:
        centers = unique
    else:
        centers = [points[rnd.randrange(len(points))]]
        # k-means++ seeding
        for _ in range(k - 1):
            distances = [min(sqdist(p, c) for c in centers) for p in points]
            total = sum(distances)
            if total <= 0:
                break
            target = rnd.random() * total
            acc = 0.0
            for point, distance in zip(points, distances):
                acc += distance
                if acc >= target:
                    centers.append(point)
                    break

    assignments = [0] * len(points)
    for _ in range(iterations):
        sums = [[0.0, 0.0, 0.0] for _ in centers]
        counts = [0] * len(centers)
        for i, point in enumerate(points):
            best = min(range(len(centers)), key=lambda j: sqdist(point, centers[j]))
            assignments[i] = best
            bucket = sums[best]
            bucket[0] += point[0]
            bucket[1] += point[1]
            bucket[2] += point[2]
            counts[best] += 1
        moved = False
        for j, center in enumerate(centers):
            if counts[j]:
                new = (
                    sums[j][0] / counts[j],
                    sums[j][1] / counts[j],
                    sums[j][2] / counts[j],
                )
                if sqdist(new, center) > 0.01:
                    moved = True
                centers[j] = new
        if not moved:
            break

    counts = [0] * len(centers)
    for j in assignments:
        counts[j] += 1

    total = len(points)
    swatches = [
        Swatch(
            (int(round(centers[j][0])), int(round(centers[j][1])), int(round(centers[j][2]))),
            counts[j] / total,
        )
        for j in range(len(centers))
        if counts[j]
    ]
    swatches.sort(key=lambda s: s.weight, reverse=True)
    return swatches


@dataclass
class Scheme:
    mode: str
    image: Path
    swatches: list[Swatch]
    bg: str
    bg_alt: str
    bg_hi: str
    fg: str
    fg_dim: str
    accent: str
    accent_alt: str
    on_accent: str
    selection: str
    good: str
    warning: str
    urgent: str
    on_urgent: str
    ansi: dict[str, str]

    def as_dict(self) -> dict[str, str]:
        return {
            "bg": self.bg,
            "bg_alt": self.bg_alt,
            "bg_hi": self.bg_hi,
            "fg": self.fg,
            "fg_dim": self.fg_dim,
            "accent": self.accent,
            "accent_alt": self.accent_alt,
            "on_accent": self.on_accent,
            "selection": self.selection,
            "good": self.good,
            "warning": self.warning,
            "urgent": self.urgent,
            "on_urgent": self.on_urgent,
        }


def build_scheme(image: Path, swatches: list[Swatch], mode: str) -> Scheme:
    # Clusters that are big enough to be representative.
    significant = [s for s in swatches if s.weight >= 0.008] or swatches
    anchors = [s for s in significant if s.s >= 0.12]
    coloured = [s for s in significant if s.s >= 0.05]

    # A representative hue for backgrounds/foregrounds. Weighted, but ignore
    # almost-grey clusters so they do not wash out the wallpaper's tint.
    base_hue = circular_mean([(s.h, s.weight) for s in coloured])
    if base_hue is None:
        base_hue = circular_mean([(s.h, s.weight) for s in anchors]) or 220.0

    base_sat = (
        sum(s.s * s.weight for s in coloured) / sum(s.weight for s in coloured)
        if coloured else 0.12
    )

    # Accent = the most chromatic reasonably common colour in the image.
    accent_swatch = max(significant, key=lambda s: (s.s, s.weight))
    accent_h = accent_swatch.h if accent_swatch.s >= 0.08 else base_hue
    accent_s = accent_swatch.s if accent_swatch.s >= 0.08 else 0.12

    # Secondary accent: a different hue if the image has one.
    alternatives = [
        s for s in significant
        if abs(hue_delta(s.h, accent_h)) > 30 and s.s >= 0.10
    ]
    if alternatives:
        alt = max(alternatives, key=lambda s: s.s * math.sqrt(max(s.weight, 0.001)))
        alt_h = alt.h
        alt_s = alt.s
    else:
        alt_h = (accent_h + 42.0) % 360.0
        alt_s = max(accent_s * 0.8, 0.18)

    if mode == "dark":
        bg = hsl_hex(base_hue, clamp(base_sat * 0.55 + 0.10, 0.10, 0.34), 0.10)
        bg_alt = hsl_hex(base_hue, clamp(base_sat * 0.50 + 0.09, 0.09, 0.32), 0.14)
        bg_hi = hsl_hex(base_hue, clamp(base_sat * 0.45 + 0.08, 0.08, 0.30), 0.19)
        fg = hsl_hex(base_hue, clamp(base_sat * 0.28, 0.02, 0.13), 0.90)
        fg_dim = hsl_hex(base_hue, clamp(base_sat * 0.22, 0.02, 0.12), 0.62)
        accent = hsl_hex(accent_h, clamp(accent_s * 1.55, 0.40, 0.78), 0.64)
        accent_alt = hsl_hex(alt_h, clamp(alt_s * 1.25, 0.32, 0.65), 0.60)
        selection = hsl_hex(base_hue, clamp(base_sat * 0.55 + 0.10, 0.18, 0.42), 0.25)
        good_h, warn_h, urgent_h = 142.0, 46.0, 358.0
        ansi_l, ansi_bright_l = 0.62, 0.72
        ansi_sat = clamp(accent_s + 0.18, 0.30, 0.66)
    else:
        bg = hsl_hex(base_hue, clamp(base_sat * 0.22, 0.03, 0.12), 0.97)
        bg_alt = hsl_hex(base_hue, clamp(base_sat * 0.26, 0.04, 0.15), 0.91)
        bg_hi = hsl_hex(base_hue, clamp(base_sat * 0.30, 0.05, 0.18), 0.84)
        fg = hsl_hex(base_hue, clamp(base_sat * 0.30, 0.03, 0.16), 0.16)
        fg_dim = hsl_hex(base_hue, clamp(base_sat * 0.24, 0.03, 0.13), 0.40)
        accent = hsl_hex(accent_h, clamp(accent_s * 1.55, 0.42, 0.78), 0.44)
        accent_alt = hsl_hex(alt_h, clamp(alt_s * 1.25, 0.34, 0.68), 0.46)
        selection = hsl_hex(base_hue, clamp(base_sat * 0.30, 0.12, 0.30), 0.84)
        good_h, warn_h, urgent_h = 142.0, 46.0, 358.0
        ansi_l, ansi_bright_l = 0.44, 0.34
        ansi_sat = clamp(accent_s + 0.20, 0.32, 0.68)

    # ANSI palette: keep the meaning of the standard colours, but pull the
    # hues towards the wallpaper and match its saturation.
    ansi: dict[str, str] = {}
    normal_hues = {
        "red": 358.0,
        "green": good_h,
        "yellow": warn_h,
        "blue": 218.0,
        "magenta": 300.0,
        "cyan": 185.0,
    }
    for name, base in normal_hues.items():
        near = min(anchors, key=lambda s: abs(hue_delta(s.h, base)), default=None)
        hue = near.h if near and abs(hue_delta(near.h, base)) <= 30 else base
        hue = (hue + clamp(hue_delta(base_hue, hue), -8.0, 8.0)) % 360.0
        lift = 0.04 if name in ("yellow", "cyan") else 0.0
        ansi[name] = hsl_hex(hue, ansi_sat, ansi_l + lift)
        ansi["bright_" + name] = hsl_hex(hue, clamp(ansi_sat + 0.05, 0, 0.82), ansi_bright_l + lift)

    if mode == "dark":
        ansi["black"] = bg_alt
        ansi["bright_black"] = bg_hi
        ansi["white"] = fg_dim
        ansi["bright_white"] = fg
    else:
        ansi["black"] = fg
        ansi["bright_black"] = fg_dim
        ansi["white"] = bg_alt
        ansi["bright_white"] = bg

    urgent = hsl_hex(
        (urgent_h + clamp(hue_delta(base_hue, urgent_h), -6.0, 6.0)) % 360.0,
        clamp(0.52 + accent_s * 0.15, 0.52, 0.70),
        0.60 if mode == "dark" else 0.44,
    )
    warning = hsl_hex(
        (warn_h + clamp(hue_delta(base_hue, warn_h), -8.0, 8.0)) % 360.0,
        clamp(ansi_sat + 0.03, 0.35, 0.72),
        0.66 if mode == "dark" else 0.46,
    )
    good = ansi["green"]

    return Scheme(
        mode=mode,
        image=image,
        swatches=swatches,
        bg=bg,
        bg_alt=bg_alt,
        bg_hi=bg_hi,
        fg=fg,
        fg_dim=fg_dim,
        accent=accent,
        accent_alt=accent_alt,
        on_accent=readable_on(hex_to_rgb(accent)),
        selection=selection,
        good=good,
        warning=warning,
        urgent=urgent,
        on_urgent=readable_on(hex_to_rgb(urgent)),
        ansi=ansi,
    )


def hex_to_rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


# ---------------------------------------------------------------------------
# file rendering
# ---------------------------------------------------------------------------

def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    if path.exists():
        try:
            os.chmod(tmp, path.stat().st_mode & 0o7777)
        except OSError:
            pass
    os.replace(tmp, path)


def render_i3(scheme: Scheme) -> str:
    c = scheme.as_dict()
    lines = [
        "# Generated by ~/.config/i3/scripts/theme.py - do not edit.",
        f"# Wallpaper: {scheme.image}",
        f"# Mode: {scheme.mode}",
        "",
    ]
    for key in ("bg", "bg_alt", "bg_hi", "fg", "fg_dim", "accent", "accent_alt",
                "on_accent", "selection", "good", "warning", "urgent", "on_urgent"):
        lines.append(f"set ${key} {c[key]}")
    return "\n".join(lines) + "\n"


def render_i3_bar_colors(scheme: Scheme, indent: str = "    ") -> str:
    c = scheme.as_dict()
    inner = indent + "    "
    def row(label: str, border: str, background: str, text: str) -> str:
        return f"{inner}{label:<19}{border:<9} {background:<9} {text}"

    return "\n".join([
        f"{indent}colors {{",
        f"{inner}separator  {c['bg']}",
        f"{inner}background {c['bg']}",
        f"{inner}statusline {c['fg']}",
        "",
        f"{inner}#                   border    background text",
        row("focused_workspace", c["accent"], c["accent"], c["on_accent"]),
        row("active_workspace", c["bg_alt"], c["bg_alt"], c["accent_alt"]),
        row("inactive_workspace", c["bg"], c["bg"], c["fg_dim"]),
        row("urgent_workspace", c["bg"], c["bg"], c["urgent"]),
        row("binding_mode", c["bg"], c["accent"], c["on_accent"]),
        f"{indent}}}",
    ])


BAR_MARKER_START = "# >>> wallpaper-theme-bar >>>"
BAR_MARKER_END = "# <<< wallpaper-theme-bar <<<"


def update_i3_bar_colors(path: Path, scheme: Scheme) -> bool:
    """Rewrite the colour block between the markers in the i3 config.

    i3 does not expand variables inside bar { colors { ... } }, so the values
    have to be literal. Replacing only the marked block keeps the rest of the
    user's config untouched.
    """
    if not path.is_file():
        return False
    text = path.read_text(encoding="utf-8")
    pattern = re.compile(
        r"(?ms)^(?P<indent>[ \t]*)" + re.escape(BAR_MARKER_START) +
        r".*?^[ \t]*" + re.escape(BAR_MARKER_END) + r"[ \t]*$"
    )

    def replacement(match: re.Match[str]) -> str:
        indent = match.group("indent")
        return (f"{indent}{BAR_MARKER_START}\n"
                f"{render_i3_bar_colors(scheme, indent)}\n"
                f"{indent}{BAR_MARKER_END}")

    new_text, count = pattern.subn(replacement, text)
    if count:
        write(path, new_text)
    return bool(count)


def render_i3_clients(scheme: Scheme) -> str:
    c = scheme.as_dict()
    return f"""# Generated by ~/.config/i3/scripts/theme.py - do not edit.
# i3 does not expand variables in client.* colours, so these are literal.
client.focused          {c['accent']} {c['accent']} {c['on_accent']} {c['accent']}
client.unfocused        {c['bg_hi']} {c['bg']} {c['fg_dim']} {c['bg']}
client.focused_inactive {c['bg_hi']} {c['bg']} {c['fg_dim']} {c['bg']}
client.placeholder      {c['bg_hi']} {c['bg']} {c['fg_dim']} {c['bg']}
client.urgent           {c['urgent']} {c['urgent']} {c['on_urgent']} {c['urgent']}

client.background       {c['bg']}
"""


def render_env(scheme: Scheme) -> str:
    c = scheme.as_dict()
    lines = [
        "# Generated by ~/.config/i3/scripts/theme.py - do not edit.",
        f"WALLPAPER={shlex.quote(str(scheme.image))}",
        f"MODE={shlex.quote(scheme.mode)}",
        "",
    ]
    for key in ("bg", "bg_alt", "bg_hi", "fg", "fg_dim", "accent", "accent_alt",
                "on_accent", "selection", "good", "warning", "urgent", "on_urgent"):
        lines.append(f"{key.upper()}={shlex.quote(c[key])}")
    for index in range(8):
        name = ["black", "red", "green", "yellow", "blue", "magenta", "cyan", "white"][index]
        lines.append(f"COLOR{index}={shlex.quote(scheme.ansi[name])}")
    for index in range(8, 16):
        name = ["black", "red", "green", "yellow", "blue", "magenta", "cyan", "white"][index - 8]
        lines.append(f"COLOR{index}={shlex.quote(scheme.ansi['bright_' + name])}")
    return "\n".join(lines) + "\n"


def render_wal_colors_json(scheme: Scheme) -> str:
    c = scheme.as_dict()
    data = {
        "wallpaper": str(scheme.image),
        "alpha": "100",
        "special": {
            "background": c["bg"],
            "foreground": c["fg"],
            "cursor": c["accent"],
        },
        "colors": {},
    }
    for index in range(8):
        name = ["black", "red", "green", "yellow", "blue", "magenta", "cyan", "white"][index]
        data["colors"][f"color{index}"] = scheme.ansi[name]
    for index in range(8, 16):
        name = ["black", "red", "green", "yellow", "blue", "magenta", "cyan", "white"][index - 8]
        data["colors"][f"color{index}"] = scheme.ansi["bright_" + name]
    return json.dumps(data, indent=2) + "\n"


def render_wal_colors_sh(scheme: Scheme) -> str:
    c = scheme.as_dict()
    lines = [
        "# Generated by ~/.config/i3/scripts/theme.py - do not edit.",
        f"wallpaper={shlex.quote(str(scheme.image))}",
        "alpha='100'",
        f"special={shlex.quote(c['bg'])}",
        f"background={shlex.quote(c['bg'])}",
        f"foreground={shlex.quote(c['fg'])}",
        f"cursor={shlex.quote(c['accent'])}",
    ]
    for index in range(8):
        name = ["black", "red", "green", "yellow", "blue", "magenta", "cyan", "white"][index]
        lines.append(f"color{index}={shlex.quote(scheme.ansi[name])}")
    for index in range(8, 16):
        name = ["black", "red", "green", "yellow", "blue", "magenta", "cyan", "white"][index - 8]
        lines.append(f"color{index}={shlex.quote(scheme.ansi['bright_' + name])}")
    return "\n".join(lines) + "\n"


def render_alacritty(scheme: Scheme) -> str:
    c = scheme.as_dict()
    return f"""# Generated by ~/.config/i3/scripts/theme.py - do not edit.
# Wallpaper: {scheme.image}

[colors.primary]
background = "{c['bg']}"
foreground = "{c['fg']}"
dim_foreground = "{c['fg_dim']}"

[colors.cursor]
cursor = "{c['accent']}"
text = "{c['on_accent']}"

[colors.vi_mode_cursor]
cursor = "{c['fg']}"
text = "{c['bg']}"

[colors.selection]
background = "{c['selection']}"
text = "{c['fg']}"

[colors.search.matches]
background = "{c['accent']}"
foreground = "{c['on_accent']}"

[colors.search.focused_match]
background = "{c['good']}"
foreground = "{c['on_accent']}"

[colors.normal]
black = "{scheme.ansi['black']}"
red = "{scheme.ansi['red']}"
green = "{scheme.ansi['green']}"
yellow = "{scheme.ansi['yellow']}"
blue = "{scheme.ansi['blue']}"
magenta = "{scheme.ansi['magenta']}"
cyan = "{scheme.ansi['cyan']}"
white = "{scheme.ansi['white']}"

[colors.bright]
black = "{scheme.ansi['bright_black']}"
red = "{scheme.ansi['bright_red']}"
green = "{scheme.ansi['bright_green']}"
yellow = "{scheme.ansi['bright_yellow']}"
blue = "{scheme.ansi['bright_blue']}"
magenta = "{scheme.ansi['bright_magenta']}"
cyan = "{scheme.ansi['bright_cyan']}"
white = "{scheme.ansi['bright_white']}"
"""


def render_kitty(scheme: Scheme) -> str:
    c = scheme.as_dict()
    names = ["black", "red", "green", "yellow", "blue", "magenta", "cyan", "white"]
    lines = [
        "# Generated by ~/.config/i3/scripts/theme.py - do not edit.",
        f"# Wallpaper: {scheme.image}",
        "",
        f"foreground {c['fg']}",
        f"background {c['bg']}",
        f"cursor {c['accent']}",
        f"cursor_text_color {c['on_accent']}",
        f"selection_foreground {c['fg']}",
        f"selection_background {c['selection']}",
        f"url_color {c['accent']}",
        f"active_border_color {c['accent']}",
        f"inactive_border_color {c['bg_hi']}",
        "",
    ]
    for index, name in enumerate(names):
        lines.append(f"color{index} {scheme.ansi[name]}")
    for index, name in enumerate(names, start=8):
        lines.append(f"color{index} {scheme.ansi['bright_' + name]}")
    return "\n".join(lines) + "\n"


def render_bumblebee(scheme: Scheme) -> str:
    c = scheme.as_dict()
    data = {
        "icons": ["awesome-fonts"],
        "defaults": {
            "fg": c["fg"],
            "bg": c["bg"],
            "padding": "  ",
            "separator": "",
            "separator-block-width": 0,
            "default-separators": False,
        },
        "warning": {"fg": c["bg"], "bg": c["warning"]},
        "critical": {"fg": c["on_urgent"], "bg": c["urgent"]},
        "pipe": {"fg": c["fg"], "padding": ""},
        "btstatus": {
            "fg": c["fg"],
            "off": {"fg": c["fg_dim"]},
            "on": {"fg": c["accent"]},
            "connected": {"fg": c["good"]},
        },
        "volstatus": {
            "fg": c["fg"],
            "bg": c["bg"],
            "muted": {"fg": c["on_urgent"], "bg": c["urgent"]},
        },
        "batstat": {
            "fg": c["fg"],
            "charging": {"fg": c["good"]},
        },
        "cpustat": {
            "fg": c["accent"],
            "padding": "",
            "prefix": "  \uf4bc ",
            "suffix": "  ",
        },
        "memory": {"fg": c["fg"], "prefix": ""},
        "disk": {
            "fg": c["fg"],
            "padding": "",
            "prefix": "  \U000F02CA ",
            "suffix": "  ",
        },
        "pingstat": {"fg": c["fg"]},
        "wifistat": {
            "fg": c["accent"],
            "down": {"fg": c["fg_dim"]},
        },
        "netrate": {
            "padding": "",
            "rx": {"fg": c["good"], "prefix": "  \uf063 "},
            "tx": {"fg": c["accent_alt"], "prefix": "  \uf062 ", "suffix": "  "},
        },
        "date": {"fg": c["accent_alt"], "prefix": "\uf017"},
    }
    return json.dumps(data, indent=2) + "\n"


def lighten_hex(value: str, amount: float) -> str:
    """Mix a #rrggbb colour towards white by amount (0..1)."""
    r, g, b = hex_to_rgb(value)
    amount = clamp(amount, 0.0, 1.0)
    r = round(r + (255 - r) * amount)
    g = round(g + (255 - g) * amount)
    b = round(b + (255 - b) * amount)
    return f"#{r:02x}{g:02x}{b:02x}"


def hypr_rgba(value: str, alpha: float = 1.0) -> str:
    """#rrggbb -> Hyprland's rgba(rrggbbaa) notation."""
    return f"rgba({value.lstrip('#')}{round(clamp(alpha, 0.0, 1.0) * 255):02x})"


def dec_rgba(value: str, alpha: float = 1.0) -> str:
    """#rrggbb -> rgba(r, g, b, a), used by hyprlock."""
    r, g, b = hex_to_rgb(value)
    return f"rgba({r}, {g}, {b}, {alpha:g})"


def render_hypr(scheme: Scheme) -> str:
    c = scheme.as_dict()
    keys = ("bg", "bg_alt", "bg_hi", "fg", "fg_dim", "accent", "accent_alt",
            "on_accent", "selection", "good", "warning", "urgent", "on_urgent")
    lines = [
        "-- Generated by ~/.config/i3/scripts/theme.py - do not edit.",
        f"-- Wallpaper: {scheme.image}",
        f"-- Mode: {scheme.mode}",
        "",
        "return {",
    ]
    for key in keys:
        lines.append(f'    {key} = "{hypr_rgba(c[key])}",')
    lines.append(f'    accent_border = "{hypr_rgba(c["accent"], 0.33)}",')
    lines.append(f'    shadow = "{hypr_rgba(c["accent"], 0.7)}",')
    lines.append("}")
    return "\n".join(lines) + "\n"


def render_waybar_css(scheme: Scheme) -> str:
    c = scheme.as_dict()
    lines = [
        "/* Generated by ~/.config/i3/scripts/theme.py - do not edit. */",
        f"/* Wallpaper: {scheme.image} */",
        "",
    ]
    for key in ("bg", "bg_alt", "bg_hi", "fg", "fg_dim", "accent", "accent_alt",
                "on_accent", "selection", "good", "warning", "urgent", "on_urgent"):
        lines.append(f"@define-color {key} {c[key]};")
    lines.append(f"@define-color accent_bright {lighten_hex(c['accent'], 0.3)};")
    lines.append(f"@define-color accent_alt_bright {lighten_hex(c['accent_alt'], 0.35)};")
    return "\n".join(lines) + "\n"


def rofi_rgba(value: str, alpha: float) -> str:
    """#rrggbb -> rofi's rgba(r, g, b, N%) notation."""
    r, g, b = hex_to_rgb(value)
    return f"rgba({r}, {g}, {b}, {round(clamp(alpha, 0.0, 1.0) * 100)}%)"


def render_rofi(scheme: Scheme) -> str:
    c = scheme.as_dict()
    return f"""/* Generated by ~/.config/i3/scripts/theme.py - do not edit. */
* {{
    bg: {c['bg']};
    bgalt: {c['bg_alt']};
    bghi: {c['bg_hi']};
    fg: {c['fg']};
    fgdim: {c['fg_dim']};
    accent: {c['accent']};
    accentalt: {c['accent_alt']};
    onaccent: {c['on_accent']};
    urgent: {c['urgent']};
    selection: {c['selection']};

    font: "Inter 14";
    background-color: transparent;
    text-color: @fg;
}}

window {{
    background-color: {rofi_rgba(c['bg'], 0.84)};
    border: 1px;
    border-color: {rofi_rgba(c['accent'], 0.55)};
    border-radius: 18px;
    padding: 12px;
    width: 42%;
}}

mainbox {{
    padding: 2px;
    spacing: 8px;
}}

inputbar {{
    background-color: {rofi_rgba(c['bg_alt'], 0.90)};
    text-color: @fg;
    padding: 8px 12px;
    spacing: 8px;
    border-radius: 12px;
}}

prompt {{
    text-color: @accent;
}}

entry {{
    text-color: @fg;
    placeholder-color: @fgdim;
    cursor: text;
}}

case-indicator {{
    text-color: @accentalt;
}}

listview {{
    background-color: transparent;
    columns: 1;
    lines: 9;
    spacing: 2px;
    margin: 8px 0 0 0;
}}

element {{
    padding: 7px 10px;
    background-color: transparent;
    text-color: @fg;
    border-radius: 10px;
}}

element selected {{
    background-color: {rofi_rgba(c['accent'], 0.92)};
    text-color: @onaccent;
}}

element-icon {{
    size: 1.4em;
}}

element-text {{
    text-color: inherit;
}}
"""


def kde_rgb(value: str) -> str:
    return ",".join(str(v) for v in hex_to_rgb(value))


def render_kde_colors(scheme: Scheme) -> str:
    c = scheme.as_dict()
    fg = kde_rgb(c["fg"])
    fg_dim = kde_rgb(c["fg_dim"])
    accent = kde_rgb(c["accent"])
    accent_alt = kde_rgb(c["accent_alt"])
    on_accent = kde_rgb(c["on_accent"])
    bg = kde_rgb(c["bg"])
    bg_alt = kde_rgb(c["bg_alt"])
    bg_hi = kde_rgb(c["bg_hi"])
    good = kde_rgb(c["good"])
    warning = kde_rgb(c["warning"])
    urgent = kde_rgb(c["urgent"])

    def section(name: str, background: str, alternate: str) -> str:
        return "\n".join([
            f"[{name}]",
            f"BackgroundAlternate={alternate}",
            f"BackgroundNormal={background}",
            f"DecorationFocus={accent}",
            f"DecorationHover={accent_alt}",
            f"ForegroundActive={accent}",
            f"ForegroundInactive={fg_dim}",
            f"ForegroundLink={accent_alt}",
            f"ForegroundNegative={urgent}",
            f"ForegroundNeutral={warning}",
            f"ForegroundNormal={fg}",
            f"ForegroundPositive={good}",
            f"ForegroundVisited={accent}",
            "",
        ])

    selection = "\n".join([
        "[Colors:Selection]",
        f"BackgroundAlternate={accent_alt}",
        f"BackgroundNormal={accent}",
        f"DecorationFocus={accent}",
        f"DecorationHover={accent_alt}",
        f"ForegroundActive={on_accent}",
        f"ForegroundInactive={on_accent}",
        f"ForegroundLink={on_accent}",
        f"ForegroundNegative={on_accent}",
        f"ForegroundNeutral={on_accent}",
        f"ForegroundNormal={on_accent}",
        f"ForegroundPositive={on_accent}",
        f"ForegroundVisited={on_accent}",
        "",
    ])

    parts = [
        "# Generated by ~/.config/i3/scripts/theme.py - do not edit.",
        "",
        "[ColorEffects:Disabled]",
        "Color=56,56,56",
        "ColorAmount=0",
        "ColorEffect=0",
        "ContrastAmount=0.65",
        "ContrastEffect=1",
        "IntensityAmount=0.1",
        "IntensityEffect=2",
        "",
        "[ColorEffects:Inactive]",
        "ChangeSelectionColor=true",
        "Color=112,111,110",
        "ColorAmount=0.025",
        "ColorEffect=2",
        "ContrastAmount=0.1",
        "ContrastEffect=2",
        "Enable=false",
        "IntensityAmount=0",
        "IntensityEffect=0",
        "",
        section("Colors:Button", bg_alt, bg_hi),
        section("Colors:Complementary", bg_alt, bg_hi),
        section("Colors:Header", bg_alt, bg_hi),
        section("Colors:Header][Inactive", bg, bg_alt),
        selection,
        section("Colors:Tooltip", bg_alt, bg_hi),
        section("Colors:View", bg, bg_hi),
        section("Colors:Window", bg, bg_alt),
        "[General]",
        "ColorScheme=WallpaperDark",
        "Name=Wallpaper Dark",
        "shadeSortColumn=true",
        "",
        "[WM]",
        f"activeBackground={bg_alt}",
        f"activeBlend={fg}",
        f"activeForeground={fg}",
        f"inactiveBackground={bg}",
        f"inactiveBlend={fg_dim}",
        f"inactiveForeground={fg_dim}",
        "",
    ]
    return "\n".join(parts)


def render_omp(scheme: Scheme) -> str:
    c = scheme.as_dict()
    theme = {
        "$schema": "https://raw.githubusercontent.com/JanDeDobbeleer/oh-my-posh/main/themes/schema.json",
        "version": 3,
        "final_space": True,
        "console_title_template": "{{ .Folder }} | {{ .Shell }}",
        "blocks": [
            {
                "type": "prompt",
                "alignment": "left",
                "segments": [
                    {
                        "type": "session",
                        "style": "diamond",
                        "leading_diamond": "\ue0b6",
                        "trailing_diamond": "\ue0b4",
                        "foreground": c["on_accent"],
                        "background": c["accent"],
                        "template": " {{ .UserName }}@{{ .HostName }} ",
                    },
                    {
                        "type": "path",
                        "style": "powerline",
                        "powerline_symbol": "\ue0b0",
                        "foreground": c["fg"],
                        "background": c["bg_alt"],
                        "template": " {{ .Path }} ",
                        "properties": {
                            "style": "folder",
                            "folder_separator_icon": " \ue0b1 ",
                            "home_icon": "~",
                        },
                    },
                    {
                        "type": "git",
                        "style": "powerline",
                        "powerline_symbol": "\ue0b0",
                        "foreground": c["fg"],
                        "background": c["selection"],
                        "template": "{{ if .HEAD }} {{ .HEAD }}{{ if gt .Ahead 0 }} \uf062{{ .Ahead }}{{ end }}{{ if gt .Behind 0 }} \uf063{{ .Behind }}{{ end }}{{ if .Working.Changed }} \uf044 {{ .Working.String }}{{ end }}{{ if .Staging.Changed }} \uf046 {{ .Staging.String }}{{ end }}{{ if gt .StashCount 0 }} \uf692 {{ .StashCount }}{{ end }} {{ end }}",
                        "properties": {
                            "branch_max_length": 32,
                            "fetch_status": True,
                            "fetch_stash_count": True,
                            "fetch_upstream_icon": True,
                        },
                    },
                    {
                        "type": "node",
                        "style": "powerline",
                        "powerline_symbol": "\ue0b0",
                        "foreground": c["on_accent"],
                        "background": c["good"],
                        "template": "{{ if .Full }} \ue718 {{ .Full }} {{ end }}",
                        "properties": {
                            "fetch_version": True,
                        },
                    },
                    {
                        "type": "python",
                        "style": "powerline",
                        "powerline_symbol": "\ue0b0",
                        "foreground": c["on_accent"],
                        "background": c["warning"],
                        "template": "{{ if .Venv }} \ue73c {{ .Venv }} {{ end }}",
                        "properties": {
                            "display_mode": "environment",
                            "fetch_virtual_env": True,
                        },
                    },
                    {
                        "type": "go",
                        "style": "powerline",
                        "powerline_symbol": "\ue0b0",
                        "foreground": c["on_accent"],
                        "background": c["accent_alt"],
                        "template": "{{ if .Full }} \ue627 {{ .Full }} {{ end }}",
                        "properties": {
                            "fetch_version": True,
                        },
                    },
                    {
                        "type": "executiontime",
                        "style": "powerline",
                        "powerline_symbol": "\ue0b0",
                        "foreground": c["fg"],
                        "background": c["bg_hi"],
                        "template": "{{ if .FormattedMs }} \uf252 {{ .FormattedMs }} {{ end }}",
                        "properties": {
                            "threshold": 500,
                        },
                    },
                    {
                        "type": "status",
                        "style": "powerline",
                        "powerline_symbol": "\ue0b0",
                        "foreground": c["on_accent"],
                        "background": c["good"],
                        "background_templates": [
                            "{{ if gt .Code 0 }}" + c["urgent"] + "{{ else }}" + c["good"] + "{{ end }}"
                        ],
                        "template": "{{ if gt .Code 0 }}\uf00d {{ .Code }}{{ else }}\uf00c{{ end }}",
                        "properties": {
                            "always_enabled": True,
                        },
                    },
                ],
            },
        ],
    }
    return json.dumps(theme, indent=2, ensure_ascii=False) + "\n"


def render_mako(scheme: Scheme) -> str:
    c = scheme.as_dict()
    return f"""# Generated by ~/.config/i3/scripts/theme.py - do not edit.
font=Inter 11
background-color={c['bg']}
text-color={c['fg']}
border-color={c['accent']}
progress-color=over {c['selection']}
border-size=1
border-radius=0
padding=8
margin=6
default-timeout=5000
"""


def render_hyprpaper(scheme: Scheme) -> str:
    return f"""# Generated by ~/.config/i3/scripts/theme.py - do not edit.
preload = {scheme.image}
wallpaper = , {scheme.image}
splash = false
ipc = on
"""


def render_wallust(scheme: Scheme) -> str:
    names = ["black", "red", "green", "yellow", "blue", "magenta", "cyan", "white"]
    lines = [
        "# Generated by ~/.config/i3/scripts/theme.py - do not edit.",
        f"# Wallpaper: {scheme.image}",
        "",
    ]
    for index, name in enumerate(names):
        lines.append(f"$color{index} = {dec_rgba(scheme.ansi[name])}")
    for index, name in enumerate(names, start=8):
        lines.append(f"$color{index} = {dec_rgba(scheme.ansi['bright_' + name])}")
    return "\n".join(lines) + "\n"


def write_wallpaper_effects(image: Path) -> None:
    """Refresh the PNG files the JaKooLit-style hyprlock config uses."""
    HYPR_EFFECTS_DIR.mkdir(parents=True, exist_ok=True)
    for target in (
        HYPR_EFFECTS_DIR / ".wallpaper_modified.png",
        HYPR_EFFECTS_DIR / ".wallpaper_current.png",
    ):
        tmp = target.with_name(target.name + ".tmp")
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(image),
             "-frames:v", "1", "-c:v", "png", "-f", "image2", str(tmp)],
            check=True,
        )
        os.replace(tmp, target)


def render_hyprlock(scheme: Scheme) -> str:
    c = scheme.as_dict()
    return f"""# Generated by ~/.config/i3/scripts/theme.py - do not edit.
general {{
    hide_cursor = true
    grace = 0
}}

background {{
    monitor =
    path = {scheme.image}
    color = {dec_rgba(c['bg'])}
    blur_passes = 2
    brightness = 0.9
    contrast = 1.0
    vibrancy = 0.0
    vibrancy_darkness = 0.0
}}

input-field {{
    monitor =
    size = 280, 46
    outline_thickness = 1
    dots_size = 0.25
    dots_spacing = 0.15
    dots_center = true
    rounding = 0
    outer_color = {dec_rgba(c['accent'])}
    inner_color = {dec_rgba(c['bg'])}
    font_color = {dec_rgba(c['fg'])}
    fade_on_empty = false
    placeholder_text = <span foreground="{c['fg_dim']}">Password...</span>
    hide_input = false
    position = 0, -20
    halign = center
    valign = center
}}

label {{
    monitor =
    text = $TIME
    color = {dec_rgba(c['fg'], 0.85)}
    font_size = 22
    font_family = Inter
    position = 0, 70
    halign = center
    valign = center
}}
"""


def render_hyprlock_colors(scheme: Scheme) -> str:
    c = scheme.as_dict()
    return f"""# Generated by ~/.config/i3/scripts/theme.py - do not edit.
$entry_border_color = {dec_rgba(c['accent'])}
$entry_background_color = {dec_rgba(c['selection'], 0.65)}
$entry_color = {dec_rgba(c['fg'])}
$text_color = {dec_rgba(c['fg'])}
$font_family = Inter
$font_family_clock = Inter
"""


def render_btop(scheme: Scheme) -> str:
    c = scheme.as_dict()
    cool, mid, warm = c["accent"], c["accent_alt"], c["urgent"]
    lines = [
        "# Generated by ~/.config/i3/scripts/theme.py - do not edit.",
        f"# Wallpaper: {scheme.image}",
        f'theme[main_bg]="{c["bg"]}"',
        f'theme[main_fg]="{c["fg"]}"',
        f'theme[title]="{c["accent"]}"',
        f'theme[hi_fg]="{c["accent"]}"',
        f'theme[selected_bg]="{c["selection"]}"',
        f'theme[selected_fg]="{c["fg"]}"',
        f'theme[inactive_fg]="{c["fg_dim"]}"',
        f'theme[proc_misc]="{c["accent_alt"]}"',
        f'theme[cpu_box]="{c["bg_hi"]}"',
        f'theme[mem_box]="{c["bg_hi"]}"',
        f'theme[net_box]="{c["bg_hi"]}"',
        f'theme[proc_box]="{c["bg_hi"]}"',
        f'theme[div_line]="{c["bg_hi"]}"',
    ]
    for group in ("temp", "cpu"):
        lines += [
            f'theme[{group}_start]="{cool}"',
            f'theme[{group}_mid]="{mid}"',
            f'theme[{group}_end]="{warm}"',
        ]
    for group, end in (("free", cool), ("cached", mid), ("available", mid), ("used", warm),
                       ("download", cool), ("upload", mid)):
        lines += [
            f'theme[{group}_start]="{cool}"',
            f'theme[{group}_mid]="{mid}"',
            f'theme[{group}_end]="{end}"',
        ]
    lines.append("")
    return "\n".join(lines)


def render_picom(scheme: Scheme) -> str:
    return (
        "# Generated by ~/.config/i3/scripts/theme.py - do not edit.\n"
        f'shadow-color = "{scheme.as_dict()["accent"]}";\n'
    )


def render_nvim(scheme: Scheme) -> str:
    c = scheme.as_dict()

    def q(value: str) -> str:
        return json.dumps(value)

    def hl(name: str, **opts: object) -> str:
        fields = []
        for key, value in opts.items():
            if isinstance(value, bool):
                fields.append(f"{key} = {'true' if value else 'false'}")
            else:
                fields.append(f"{key} = {q(str(value))}")
        return f"set(0, {q(name)}, {{ {', '.join(fields)} }})"

    ansi_names = ["black", "red", "green", "yellow", "blue", "magenta", "cyan", "white"]
    ansi = [scheme.ansi[name] for name in ansi_names]
    ansi += [scheme.ansi["bright_" + name] for name in ansi_names]

    lines = [
        "-- Generated by ~/.config/i3/scripts/theme.py - do not edit.",
        f"-- Wallpaper: {scheme.image}",
        f"-- Mode: {scheme.mode}",
        "",
        f"vim.o.background = {q(scheme.mode)}",
        'vim.cmd("hi clear")',
        'if vim.fn.exists("syntax_on") == 1 then',
        '  vim.cmd("syntax reset")',
        "end",
        'vim.g.colors_name = "wallpaper"',
        "",
        "local set = vim.api.nvim_set_hl",
        "",
        hl("Normal", fg=c["fg"], bg=c["bg"]),
        hl("NormalNC", link="Normal"),
        hl("NormalFloat", fg=c["fg"], bg=c["bg_alt"]),
        hl("FloatBorder", fg=c["accent"], bg=c["bg_alt"]),
        hl("Cursor", fg=c["on_accent"], bg=c["accent"]),
        hl("lCursor", link="Cursor"),
        hl("CursorLine", bg=c["bg_alt"]),
        hl("CursorColumn", bg=c["bg_alt"]),
        hl("ColorColumn", bg=c["bg_alt"]),
        hl("LineNr", fg=c["fg_dim"]),
        hl("LineNrAbove", fg=c["fg_dim"]),
        hl("LineNrBelow", fg=c["fg_dim"]),
        hl("CursorLineNr", fg=c["accent"], bold=True),
        hl("SignColumn", fg=c["fg_dim"], bg=c["bg"]),
        hl("FoldColumn", fg=c["fg_dim"], bg=c["bg"]),
        hl("Folded", fg=c["fg_dim"], bg=c["bg_hi"]),
        hl("VertSplit", fg=c["bg_hi"], bg=c["bg"]),
        hl("WinSeparator", link="VertSplit"),
        hl("StatusLine", fg=c["fg"], bg=c["bg_alt"]),
        hl("StatusLineNC", fg=c["fg_dim"], bg=c["bg_hi"]),
        hl("WinBar", fg=c["fg"], bg=c["bg_alt"],
           bold=True),
        hl("WinBarNC", fg=c["fg_dim"], bg=c["bg_alt"]),
        hl("TabLine", fg=c["fg_dim"], bg=c["bg_alt"]),
        hl("TabLineSel", fg=c["on_accent"], bg=c["accent"], bold=True),
        hl("TabLineFill", bg=c["bg_hi"]),
        hl("Pmenu", fg=c["fg"], bg=c["bg_alt"]),
        hl("PmenuSel", fg=c["on_accent"], bg=c["accent"], bold=True),
        hl("PmenuSbar", bg=c["bg_hi"]),
        hl("PmenuThumb", bg=c["accent"]),
        hl("Visual", bg=c["selection"]),
        hl("VisualNOS", link="Visual"),
        hl("Search", fg=c["on_accent"], bg=c["accent"]),
        hl("IncSearch", fg=c["on_accent"], bg=c["accent_alt"]),
        hl("CurSearch", link="IncSearch"),
        hl("MatchParen", fg=c["accent"], bold=True, underline=True),
        hl("Directory", fg=c["accent"]),
        hl("Title", fg=c["accent"], bold=True),
        hl("Question", fg=c["good"]),
        hl("MoreMsg", fg=c["good"]),
        hl("ModeMsg", fg=c["fg"], bold=True),
        hl("NonText", fg=c["bg_hi"]),
        hl("SpecialKey", fg=c["fg_dim"]),
        hl("Whitespace", fg=c["bg_hi"]),
        hl("EndOfBuffer", fg=c["bg"]),
        hl("ErrorMsg", fg=c["urgent"], bold=True),
        hl("WarningMsg", fg=c["warning"], bold=True),
        hl("Error", fg=c["urgent"], bold=True),
        hl("Todo", fg=c["on_accent"], bg=c["warning"], bold=True),
        hl("Comment", fg=c["fg_dim"], italic=True),
        hl("Constant", fg=c["accent_alt"]),
        hl("String", fg=c["good"]),
        hl("Character", link="String"),
        hl("Number", fg=c["warning"]),
        hl("Boolean", fg=c["warning"]),
        hl("Float", link="Number"),
        hl("Identifier", fg=c["fg"]),
        hl("Function", fg=c["accent"], bold=True),
        hl("Statement", fg=c["accent_alt"]),
        hl("Conditional", link="Statement"),
        hl("Repeat", link="Statement"),
        hl("Label", link="Statement"),
        hl("Operator", fg=c["fg"]),
        hl("Keyword", fg=c["accent_alt"], bold=True),
        hl("Exception", link="Statement"),
        hl("PreProc", fg=c["accent_alt"]),
        hl("Include", link="PreProc"),
        hl("Define", link="PreProc"),
        hl("Macro", link="PreProc"),
        hl("PreCondit", link="PreProc"),
        hl("Type", fg=c["warning"]),
        hl("StorageClass", fg=c["warning"]),
        hl("Structure", fg=c["warning"]),
        hl("Typedef", fg=c["warning"]),
        hl("Special", fg=c["accent"]),
        hl("SpecialChar", link="Special"),
        hl("Tag", link="Special"),
        hl("Delimiter", fg=c["fg_dim"]),
        hl("SpecialComment", link="Special"),
        hl("Debug", fg=c["urgent"]),
        hl("Underlined", fg=c["accent"], underline=True),
        hl("Ignore", fg=c["fg_dim"]),
        hl("QuickFixLine", bg=c["selection"]),
        hl("Added", fg=c["good"]),
        hl("Changed", fg=c["warning"]),
        hl("Removed", fg=c["urgent"]),
        hl("DiffAdd", fg=c["good"], bg=c["bg_alt"]),
        hl("DiffChange", fg=c["warning"], bg=c["bg_alt"]),
        hl("DiffDelete", fg=c["urgent"], bg=c["bg_alt"]),
        hl("DiffText", fg=c["on_accent"], bg=c["accent"]),
        hl("DiagnosticError", fg=c["urgent"]),
        hl("DiagnosticWarn", fg=c["warning"]),
        hl("DiagnosticInfo", fg=c["accent"]),
        hl("DiagnosticHint", fg=c["good"]),
        hl("DiagnosticUnderlineError", undercurl=True, sp=c["urgent"]),
        hl("DiagnosticUnderlineWarn", undercurl=True, sp=c["warning"]),
        hl("DiagnosticUnderlineInfo", undercurl=True, sp=c["accent"]),
        hl("DiagnosticUnderlineHint", undercurl=True, sp=c["good"]),
        hl("LspReferenceText", bg=c["bg_hi"]),
        hl("LspReferenceRead", bg=c["bg_hi"]),
        hl("LspReferenceWrite", bg=c["bg_hi"]),
        "",
        'for group, target in pairs({',
        '  ["@comment"] = "Comment",',
        '  ["@string"] = "String",',
        '  ["@number"] = "Number",',
        '  ["@boolean"] = "Boolean",',
        '  ["@constant"] = "Constant",',
        '  ["@function"] = "Function",',
        '  ["@keyword"] = "Keyword",',
        '  ["@type"] = "Type",',
        '  ["@variable"] = "Normal",',
        '  ["@operator"] = "Operator",',
        '  ["@punctuation"] = "Delimiter",',
        '  ["@parameter"] = "Normal",',
        '  ["@property"] = "Identifier",',
        '  ["@field"] = "Identifier",',
        '  ["@method"] = "Function",',
        '  ["@namespace"] = "Identifier",',
        '}) do',
        '  set(0, group, { link = target })',
        "end",
        "",
        "local ansi = {",
    ]
    lines += [f'  "{color}",' for color in ansi]
    lines += [
        "}",
        "for i, color in ipairs(ansi) do",
        '  vim.g["terminal_color_" .. (i - 1)] = color',
        "end",
        "",
    ]
    return "\n".join(lines)


def firefox_chrome_dirs() -> list[Path]:
    """Firefox profiles that carry a userChrome.css."""
    root = CONFIG / "mozilla" / "firefox"
    if not root.is_dir():
        return []
    return sorted(d for d in root.glob("*/chrome") if (d / "userChrome.css").is_file())


def blend(top: tuple[int, int, int], bottom: tuple[int, int, int],
          alpha: float) -> tuple[int, int, int]:
    """Composite `top` at `alpha` over `bottom` (plain sRGB alpha blending)."""
    return tuple(round(alpha * t + (1.0 - alpha) * b) for t, b in zip(top, bottom))


def chrome_alpha(scheme: Scheme, minimum: float = 4.5,
                 dim_minimum: float = 2.0) -> float:
    """Lowest tint opacity that keeps the chrome text readable.

    The toolbar is tinted with the scheme background, the blurred wallpaper
    shows through the rest, so the colour actually behind the text is
    `alpha * bg + (1 - alpha) * wallpaper`. Pick the smallest alpha whose
    composite still has `minimum` contrast against the foreground colour
    (and `dim_minimum` against the dimmed foreground used for placeholders).
    """
    bg = hex_to_rgb(scheme.bg)
    fg = hex_to_rgb(scheme.fg)
    dim = hex_to_rgb(scheme.fg_dim)
    picks = [s for s in scheme.swatches if s.weight >= 0.05]
    if not picks:
        picks = sorted(scheme.swatches, key=lambda s: s.weight, reverse=True)[:3]
    for step in range(45, 91):  # 0.45 .. 0.90
        alpha = step / 100.0
        composites = [blend(bg, s.rgb, alpha) for s in picks]
        if all(contrast(fg, c) >= minimum and contrast(dim, c) >= dim_minimum
               for c in composites):
            return alpha
    return 0.90


def render_userchrome(scheme: Scheme) -> str:
    c = scheme.as_dict()
    alpha = chrome_alpha(scheme)
    tint = " ".join(str(channel) for channel in hex_to_rgb(c["bg"]))
    if scheme.mode == "dark":
        border = "rgb(255 255 255 / 0.12)"
        shadow = "0 1px 2px rgb(0 0 0 / 0.9)"
    else:
        border = "rgb(0 0 0 / 0.10)"
        shadow = "0 1px 1px rgb(255 255 255 / 0.75)"
    return f"""/* Generated by ~/.config/i3/scripts/theme.py - do not edit. */
/* Wallpaper: {scheme.image} */
/* Chrome: {scheme.mode} */

:root {{
  /* Frosted-glass chrome: tint and text colours come from the wallpaper, and
     --a is the smallest opacity that keeps the text readable on top of the
     blurred backdrop. */
  --t: {tint};
  --a: {alpha:.2f};
  --content: {min(alpha + 0.08, 0.95):.2f};
  --solid: {min(alpha + 0.25, 0.97):.2f};
  --fg: {c['fg']};
  --fg-dim: {c['fg_dim']};
  --accent: {c['accent']};
  --on-accent: {c['on_accent']};
  --glass-border: {border};
  --glass-shadow: {shadow};
}}
"""


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def fehbg_image() -> Path | None:
    """The wallpaper currently painted by feh, according to ~/.fehbg."""
    fehbg = HOME / ".fehbg"
    if fehbg.is_file():
        match = re.search(r"""['"]([^'"]+\.(?:png|jpe?g|webp|bmp|gif))['"]""",
                          fehbg.read_text(encoding="utf-8", errors="replace"), re.I)
        if match and Path(match.group(1)).is_file():
            return Path(match.group(1))
    return None


def current_image() -> Path | None:
    if STATE_FILE.is_file():
        candidate = STATE_FILE.read_text(encoding="utf-8").strip()
        if candidate and Path(candidate).is_file():
            return Path(candidate)
    displayed = fehbg_image()
    if displayed is not None:
        return displayed
    for folder in (CONFIG / "wallpapers", HOME / "Pictures", HOME / "Downloads"):
        if folder.is_dir():
            for entry in sorted(folder.iterdir()):
                if entry.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".bmp"}:
                    return entry
    return None


def hyprpaper_image() -> Path | None:
    """The wallpaper currently configured for hyprpaper (Wayland session)."""
    if not HYPRPAPER_CONF.is_file():
        return None
    for line in HYPRPAPER_CONF.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line.startswith(("wallpaper", "preload")):
            continue
        _, _, value = line.partition("=")
        # "wallpaper = , /path" (monitor selector is optional)
        value = value.rsplit(",", 1)[-1].strip()
        candidate = Path(value).expanduser()
        if candidate.is_file():
            return candidate
    return None


def displayed_image() -> Path | None:
    """The wallpaper on screen, even if its palette has not been applied yet."""
    if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE") or os.environ.get("WAYLAND_DISPLAY"):
        image = hyprpaper_image() or current_image()
        if image is not None:
            return image
    return fehbg_image() or current_image()


def reload_kitty() -> None:
    """Ask all running kitty instances to reload their config (theme.conf)."""
    if shutil.which("pkill") is None:
        return
    subprocess.run(
        ["pkill", "-USR1", "-x", "kitty"],
        check=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def read_mode() -> str:
    mode_file = I3_THEME / "mode"
    if mode_file.is_file():
        value = mode_file.read_text(encoding="utf-8").strip().lower()
        if value in {"dark", "light", "auto"}:
            return value
    return "dark"


def main() -> int:
    parser = argparse.ArgumentParser(description="Wallpaper-adaptive desktop colours")
    parser.add_argument("image", nargs="?", help="wallpaper image")
    parser.add_argument("--mode", choices=["dark", "light", "auto"], help="theme brightness")
    parser.add_argument("--firefox-mode", choices=["dark", "light", "auto"],
                        help="Firefox chrome brightness (default: auto, follows the wallpaper)")
    parser.add_argument("--size", type=int, default=120, help="sampling size (default 120)")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--print-current", action="store_true",
                        help="print the current wallpaper path and exit")
    parser.add_argument("--print-displayed", action="store_true",
                        help="print the displayed wallpaper path and exit")
    args = parser.parse_args()

    if args.print_displayed:
        image = displayed_image()
        if image is None:
            return 1
        print(image.resolve())
        return 0

    if args.print_current:
        image = current_image()
        if image is None:
            return 1
        print(image.resolve())
        return 0

    image = Path(args.image).expanduser() if args.image else current_image()
    if image is None or not image.is_file():
        print("theme.py: no wallpaper found (pass an image path or set ~/.fehbg)",
              file=sys.stderr)
        return 1
    image = image.resolve()

    mode = args.mode or os.environ.get("WALLPAPER_THEME_MODE") or read_mode()
    pixels = load_pixels(image, max(32, args.size))
    average = sum(luminance(p) for p in pixels) / len(pixels)

    if mode == "auto":
        mode = "light" if average > BRIGHT_THRESHOLD else "dark"

    swatches = kmeans(pixels)
    scheme = build_scheme(image, swatches, mode)

    # Firefox chrome picks its own brightness, so a light wallpaper gets a white
    # chrome even when the rest of the desktop stays dark (and vice versa).
    firefox_mode = args.firefox_mode or os.environ.get("FIREFOX_THEME_MODE") or "auto"
    if firefox_mode == "auto":
        firefox_mode = "light" if average > BRIGHT_THRESHOLD else "dark"
    firefox_scheme = (
        scheme if firefox_mode == mode
        else build_scheme(image, swatches, firefox_mode)
    )

    I3_THEME.mkdir(parents=True, exist_ok=True)
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    WAL_DIR.mkdir(parents=True, exist_ok=True)
    if not (I3_THEME / "mode").exists():
        write(I3_THEME / "mode", "dark\n")

    write(I3_THEME / "colors.conf", render_i3(scheme))
    write(I3_THEME / "client-colors.conf", render_i3_clients(scheme))
    update_i3_bar_colors(CONFIG / "i3" / "config", scheme)
    write(I3_THEME / "colors.env", render_env(scheme))
    write(I3_THEME / "picom.conf", render_picom(scheme))
    write(I3_THEME / "palette.json", json.dumps({
        "image": str(image),
        "mode": mode,
        "colours": scheme.as_dict(),
        "ansi": scheme.ansi,
        "extracted": [
            {"hex": rgb_hex(s.rgb), "weight": round(s.weight, 4)} for s in swatches
        ],
    }, indent=2) + "\n")
    write(ALACRITTY_THEME, render_alacritty(scheme))
    write(KITTY_THEME, render_kitty(scheme))
    write(BUMBLEBEE_THEME, render_bumblebee(scheme))
    write(BTOP_THEME, render_btop(scheme))
    write(NVIM_COLORSCHEME, render_nvim(scheme))
    write(HYPR_COLORS, render_hypr(scheme))
    write(HYPRPAPER_CONF, render_hyprpaper(scheme))
    if not HYPRLOCK_CONF.exists():
        write(HYPRLOCK_CONF, render_hyprlock(scheme))
    write(HYPRLOCK_COLORS, render_hyprlock_colors(scheme))
    write(HYPR_WALLUST, render_wallust(scheme))
    write_wallpaper_effects(image)
    write(WAYBAR_COLORS, render_waybar_css(scheme))
    write(ROFI_THEME, render_rofi(scheme))
    write(MAKO_CONFIG, render_mako(scheme))
    write(OMP_THEME, render_omp(scheme))
    write(KDE_COLORSCHEME, render_kde_colors(scheme))
    for chrome_dir in firefox_chrome_dirs():
        write(chrome_dir / "theme.css", render_userchrome(firefox_scheme))
    write(WAL_DIR / "colors.json", render_wal_colors_json(scheme))
    write(WAL_DIR / "colors.sh", render_wal_colors_sh(scheme))
    write(STATE_FILE, str(image) + "\n")

    # Apply regenerated kitty colors to already-open terminals.
    reload_kitty()

    if not args.quiet:
        c = scheme.as_dict()
        print(f"wallpaper : {image}")
        print(f"mode      : {mode}")
        print(f"background: {c['bg']}   foreground: {c['fg']}")
        print(f"accent    : {c['accent']}   alt: {c['accent_alt']}")
        if firefox_chrome_dirs():
            print(f"firefox   : {firefox_mode} chrome (wallpaper luminance {average:.2f})"
                  " - restart Firefox to apply")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
