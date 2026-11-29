#!/usr/bin/env python3
"""Run i3status and inject a Bluetooth status block into its i3bar output."""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
COLORS_ENV = CONFIG / "i3" / "theme" / "colors.env"
ICON_ON = "\U000F00AF"
ICON_OFF = "\U000F00B2"
ICON_CONNECTED = "\U000F00B1"


def theme_colors():
    try:
        values = {}
        for line in COLORS_ENV.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, value = line.split("=", 1)
                values[key] = value.strip().strip("'\"")
        return values["FG"], values["FG_DIM"], values["ACCENT"], values["GOOD"]
    except Exception:
        return "#e6e3e8", "#a095a7", "#a15ceb", "#5ede9e"


def run(command, timeout=2):
    return subprocess.check_output(
        command, text=True, stderr=subprocess.DEVNULL, timeout=timeout
    ).strip()


def bluetooth_status():
    _fg, dim, accent, good = theme_colors()
    if not shutil.which("systemctl") or not shutil.which("busctl"):
        return "{} off".format(ICON_OFF), dim

    try:
        active = subprocess.run(
            ["systemctl", "is-active", "--quiet", "bluetooth"],
            stderr=subprocess.DEVNULL,
            timeout=1,
        ).returncode == 0
    except Exception:
        active = False
    if not active:
        return "{} off".format(ICON_OFF), dim

    try:
        tree = run(["busctl", "--system", "tree", "org.bluez"])
    except Exception:
        return "{} on".format(ICON_ON), accent

    adapters = [line.strip() for line in tree.splitlines()
                if re.match(r"^/org/bluez/hci\d+$", line.strip())]
    if not adapters:
        return "{} off".format(ICON_OFF), dim

    adapter = adapters[0]
    try:
        powered = run([
            "busctl", "--system", "get-property", "org.bluez",
            adapter, "org.bluez.Adapter1", "Powered",
        ]).endswith("true")
    except Exception:
        return "{} on".format(ICON_ON), accent
    if not powered:
        return "{} off".format(ICON_OFF), dim

    devices = [line.strip() for line in tree.splitlines()
               if re.match(r"^/org/bluez/hci\d+/dev_", line.strip())]
    for path in devices:
        try:
            connected = run([
                "busctl", "--system", "get-property", "org.bluez",
                path, "org.bluez.Device1", "Connected",
            ]).endswith("true")
        except Exception:
            continue
        if not connected:
            continue
        name = ""
        for prop in ("Name", "Alias"):
            try:
                value = run([
                    "busctl", "--system", "get-property", "org.bluez",
                    path, "org.bluez.Device1", prop,
                ])
            except Exception:
                continue
            match = re.match(r'^s\s+"(.*)"$', value)
            if match and match.group(1):
                name = match.group(1)
                break
        if len(name) > 24:
            name = name[:23] + "..."
        return "{} {}".format(ICON_CONNECTED, name or "device"), good

    return "{} on".format(ICON_ON), accent


def bluetooth_block():
    text, colour = bluetooth_status()
    return {
        "full_text": text,
        "name": "bluetooth",
        "color": colour,
        "separator": False,
        "separator_block_width": 20,
    }


def main():
    if len(sys.argv) < 2:
        print("usage: topbar-status.py <i3status-config>", file=sys.stderr)
        return 2

    process = subprocess.Popen(
        ["i3status", "-c", sys.argv[1]],
        stdout=subprocess.PIPE,
        text=True,
        bufsize=1,
    )
    if process.stdout is None:
        return 1

    for raw_line in process.stdout:
        line = raw_line.rstrip("\n")
        prefix = ""
        payload = line
        if payload.startswith(","):
            prefix, payload = ",", payload[1:]
        comma = payload.endswith(",")
        if comma:
            payload = payload[:-1]
        if payload.startswith("[") and payload.endswith("]"):
            try:
                blocks = json.loads(payload)
            except Exception:
                print(line, flush=True)
                continue
            blocks.insert(0, bluetooth_block())
            output = prefix + json.dumps(blocks, separators=(",", ":"))
            if comma:
                output += ","
            print(output, flush=True)
        else:
            print(line, flush=True)


if __name__ == "__main__":
    raise SystemExit(main())
