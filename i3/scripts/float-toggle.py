#!/usr/bin/env python3
"""Toggle the focused window between tiled and a centered 60%x70% float."""

from __future__ import annotations

import json
import subprocess
import sys


def run(command: str) -> None:
    subprocess.run(["i3-msg", "-q", command], check=False,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def focused_node(node: dict) -> dict | None:
    if node.get("focused"):
        return node
    for child in node.get("nodes", []) + node.get("floating_nodes", []):
        found = focused_node(child)
        if found is not None:
            return found
    return None


def main() -> int:
    try:
        tree = json.loads(subprocess.check_output(["i3-msg", "-t", "get_tree"]))
    except (OSError, subprocess.SubprocessError, ValueError):
        return 1

    node = focused_node(tree)
    if node is None:
        return 0

    if node.get("floating") in ("user_on", "auto_on"):
        run("floating disable")
    else:
        run("floating enable; resize set 60 ppt 70 ppt; move position center")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
