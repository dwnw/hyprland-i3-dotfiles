# pylint: disable=C0111,R0903
"""Bluetooth status for the bottom bar."""

import re
import shutil
import subprocess

import core.decorators
import core.module
import core.widget

ICON_ON = "\U000F00AF"
ICON_OFF = "\U000F00B2"
ICON_CONNECTED = "\U000F00B1"


class Module(core.module.Module):
    @core.decorators.every(seconds=10)
    def __init__(self, config, theme):
        super().__init__(config, theme, core.widget.Widget(self.text))
        self._text = ICON_OFF + " off"
        self._state = "off"
        self._refresh()

    def text(self, _):
        return self._text

    def state(self, _):
        return self._state

    def update(self):
        self._refresh()

    def _refresh(self):
        self._text, self._state = self._query()

    @staticmethod
    def _run(command):
        return subprocess.check_output(
            command, text=True, stderr=subprocess.DEVNULL, timeout=2
        ).strip()

    def _query(self):
        if not shutil.which("systemctl") or not shutil.which("busctl"):
            return ICON_OFF + " off", "off"
        try:
            active = subprocess.run(
                ["systemctl", "is-active", "--quiet", "bluetooth"],
                stderr=subprocess.DEVNULL,
                timeout=1,
            ).returncode == 0
        except Exception:
            active = False
        if not active:
            return ICON_OFF + " off", "off"

        try:
            tree = self._run(["busctl", "--system", "tree", "org.bluez"])
        except Exception:
            return ICON_ON + " on", "on"

        adapters = [line.strip() for line in tree.splitlines()
                    if re.match(r"^/org/bluez/hci\d+$", line.strip())]
        if not adapters:
            return ICON_OFF + " off", "off"

        adapter = adapters[0]
        try:
            powered = self._run([
                "busctl", "--system", "get-property", "org.bluez",
                adapter, "org.bluez.Adapter1", "Powered",
            ]).endswith("true")
        except Exception:
            return ICON_ON + " on", "on"
        if not powered:
            return ICON_OFF + " off", "off"

        devices = [line.strip() for line in tree.splitlines()
                   if re.match(r"^/org/bluez/hci\d+/dev_", line.strip())]
        for path in devices:
            try:
                if not self._run([
                    "busctl", "--system", "get-property", "org.bluez",
                    path, "org.bluez.Device1", "Connected",
                ]).endswith("true"):
                    continue
            except Exception:
                continue
            name = ""
            for prop in ("Name", "Alias"):
                try:
                    value = self._run([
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
            return "{} {}".format(ICON_CONNECTED, (name or "device")), "connected"
        return ICON_ON + " on", "on"
