#!/usr/bin/env python3
"""Rewrite the i3 bar colour blocks from the generated palette.

i3 does not expand variables inside bar { colors { ... } }, so the values have
to be literal. Only the marked blocks are touched.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
COLORS = CONFIG / "i3" / "theme" / "colors.conf"
I3_CONFIG = CONFIG / "i3" / "config"

START = "# >>> wallpaper-theme-bar >>>"
END = "# <<< wallpaper-theme-bar <<<"


def palette() -> dict[str, str]:
    values = {}
    for line in COLORS.read_text(encoding="utf-8").splitlines():
        match = re.match(r"set \$(\w+)\s+(#[0-9a-fA-F]{6})\s*$", line)
        if match:
            values[match.group(1)] = match.group(2)
    return values


def block(c: dict[str, str], indent: str) -> str:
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


def main() -> int:
    if not I3_CONFIG.is_file() or not COLORS.is_file():
        return 0
    colors = palette()
    missing = [key for key in
               ("bg", "bg_alt", "fg", "fg_dim", "accent", "accent_alt",
                "on_accent", "urgent")
               if key not in colors]
    if missing:
        print(f"write-i3-bar-colors: missing colours: {' '.join(missing)}")
        return 1

    text = I3_CONFIG.read_text(encoding="utf-8")
    pattern = re.compile(
        r"(?ms)^(?P<indent>[ \t]*)" + re.escape(START) +
        r".*?^[ \t]*" + re.escape(END) + r"[ \t]*$"
    )

    def replacement(match: re.Match[str]) -> str:
        indent = match.group("indent")
        return f"{indent}{START}\n{block(colors, indent)}\n{indent}{END}"

    text, count = pattern.subn(replacement, text)
    if count:
        I3_CONFIG.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
