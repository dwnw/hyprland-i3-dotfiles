#!/usr/bin/env python3
"""Update oh-my-posh segment colours from the matugen palette."""

from __future__ import annotations

import json
import os
from pathlib import Path

HOME = Path.home()
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config"))
ENV_FILE = CONFIG / "i3" / "theme" / "colors.env"
THEME_FILE = CONFIG / "oh-my-posh" / "theme.json"

MAPPING = {
    "session": ("ON_ACCENT", "ACCENT"),
    "path": ("FG", "BG_ALT"),
    "git": ("FG", "SELECTION"),
    "node": ("ON_ACCENT", "ACCENT_ALT"),
    "python": ("ON_ACCENT", "WARNING"),
    "go": ("ON_ACCENT", "ACCENT"),
    "executiontime": ("FG", "BG_HI"),
    "status": ("ON_ACCENT", "GOOD"),
}


def load_colors() -> dict[str, str]:
    colors: dict[str, str] = {}
    try:
        for raw in ENV_FILE.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            colors[key.strip()] = value.strip().strip("'\"")
    except OSError:
        pass
    return colors


def main() -> int:
    colors = load_colors()
    if not colors:
        return 0

    try:
        data = json.loads(THEME_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return 0

    for block in data.get("blocks", []):
        for segment in block.get("segments", []):
            kind = segment.get("type")
            if kind not in MAPPING:
                continue
            fg_key, bg_key = MAPPING[kind]
            segment["foreground"] = colors.get(fg_key, segment.get("foreground"))
            segment["background"] = colors.get(bg_key, segment.get("background"))
            if kind == "status":
                good = colors.get("GOOD", "#64d89e")
                bad = colors.get("URGENT", "#d45e6d")
                segment["background_templates"] = [
                    "{{ if gt .Code 0 }}" + bad + "{{ else }}" + good + "{{ end }}"
                ]

    THEME_FILE.write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
