# pylint: disable=C0111,R0903
"""Battery level for the bottom bar."""

import glob

import core.decorators
import core.module
import core.widget


class Module(core.module.Module):
    @core.decorators.every(seconds=10)
    def __init__(self, config, theme):
        super().__init__(config, theme, core.widget.Widget(self.text))
        self._text = "\uf244 n/a"
        self._state = "unknown"
        self._refresh()

    def text(self, _):
        return self._text

    def state(self, _):
        return self._state

    def update(self):
        self._refresh()

    def _refresh(self):
        batteries = sorted(glob.glob("/sys/class/power_supply/BAT*"))
        if not batteries:
            self._text = "\uf244 n/a"
            self._state = "unknown"
            return
        try:
            with open(batteries[0] + "/capacity", "r") as f:
                capacity = int(f.read().strip())
            with open(batteries[0] + "/status", "r") as f:
                status = f.read().strip().lower()
        except Exception:
            self._text = "\uf244 n/a"
            self._state = "unknown"
            return

        if status in ("charging", "full"):
            icon = "\uf240"
            self._state = "charging"
            self._text = "{} + {}%".format(icon, capacity)
            return

        self._state = "discharging"
        if capacity >= 90:
            icon = "\uf240"
        elif capacity >= 65:
            icon = "\uf241"
        elif capacity >= 40:
            icon = "\uf242"
        elif capacity >= 15:
            icon = "\uf243"
        else:
            icon = "\uf244"
        self._text = "{} {}%".format(icon, capacity)
