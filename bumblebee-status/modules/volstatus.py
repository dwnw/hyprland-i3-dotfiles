# pylint: disable=C0111,R0903
"""Speaker volume for the bottom bar."""

import re
import subprocess

import core.decorators
import core.module
import core.widget

ICON = "\uf026"
MUTE_ICON = "\ueee8"


class Module(core.module.Module):
    @core.decorators.every(seconds=2)
    def __init__(self, config, theme):
        super().__init__(config, theme, core.widget.Widget(self.text))
        self._text = ICON + " n/a"
        self._state = "unmuted"
        self._refresh()

    def text(self, _):
        return self._text

    def state(self, _):
        return self._state

    def update(self):
        self._refresh()

    def _refresh(self):
        try:
            volume = subprocess.check_output(
                ["pactl", "get-sink-volume", "@DEFAULT_SINK@"],
                text=True, stderr=subprocess.DEVNULL, timeout=2,
            )
            mute = subprocess.check_output(
                ["pactl", "get-sink-mute", "@DEFAULT_SINK@"],
                text=True, stderr=subprocess.DEVNULL, timeout=2,
            )
        except Exception:
            self._text = ICON + " n/a"
            self._state = "unmuted"
            return
        match = re.search(r"(\d+)%", volume)
        percent = match.group(1) if match else "?"
        if "yes" in mute.lower():
            self._text = "{} {}%".format(MUTE_ICON, percent)
            self._state = "muted"
        else:
            self._text = "{} {}%".format(ICON, percent)
            self._state = "unmuted"
