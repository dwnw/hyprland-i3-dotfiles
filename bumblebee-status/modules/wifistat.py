# pylint: disable=C0111,R0903
"""Wi-Fi SSID for the bottom bar."""

import re
import subprocess

import core.decorators
import core.module
import core.widget

ICON = "\uf1eb"


class Module(core.module.Module):
    @core.decorators.every(seconds=5)
    def __init__(self, config, theme):
        super().__init__(config, theme, core.widget.Widget(self.text))
        self._text = ICON + " down"
        self._state = "down"
        self._refresh()

    def text(self, _):
        return self._text

    def state(self, _):
        return self._state

    def update(self):
        self._refresh()

    def _refresh(self):
        try:
            devices = subprocess.check_output(
                ["iw", "dev"], text=True, stderr=subprocess.DEVNULL, timeout=2
            )
            match = re.search(r"Interface\s+(\S+)", devices)
            interface = match.group(1) if match else "wlan0"
            link = subprocess.check_output(
                ["iw", "dev", interface, "link"],
                text=True, stderr=subprocess.DEVNULL, timeout=2,
            )
        except Exception:
            self._text = ICON + " down"
            self._state = "down"
            return

        match = re.search(r"^\s*SSID:\s*(.+)$", link, re.MULTILINE)
        address = self._interface_address(interface)
        if match:
            ssid = match.group(1).strip()
            if address:
                self._text = "{} {}  {}".format(ICON, ssid, address)
            else:
                self._text = "{} {}".format(ICON, ssid)
            self._state = "connected"
        elif address:
            self._text = "\uf0ac {}".format(address)
            self._state = "connected"
        else:
            self._text = ICON + " down"
            self._state = "down"

    @staticmethod
    def _interface_address(interface):
        try:
            output = subprocess.check_output(
                ["ip", "-4", "-o", "addr", "show", "dev", interface, "scope", "global"],
                text=True, stderr=subprocess.DEVNULL, timeout=2,
            )
            match = re.search(r"inet\s+(\d+\.\d+\.\d+\.\d+)", output)
            if match:
                return match.group(1)
        except Exception:
            pass
        try:
            output = subprocess.check_output(
                ["ip", "-4", "route", "get", "1.1.1.1"],
                text=True, stderr=subprocess.DEVNULL, timeout=2,
            )
            match = re.search(r"\bsrc\s+(\d+\.\d+\.\d+\.\d+)", output)
            if match:
                return match.group(1)
        except Exception:
            pass
        return ""
