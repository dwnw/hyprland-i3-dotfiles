# pylint: disable=C0111,R0903
"""Shows the current CPU frequency together with CPU utilisation."""

import re

import psutil

import core.module
import core.widget


class Module(core.module.Module):
    def __init__(self, config, theme):
        super().__init__(config, theme, core.widget.Widget(self.text))
        self._ghz = 0.0
        self._load = 0
        self._warning = float(self.parameter("warning", 70))
        self._critical = float(self.parameter("critical", 90))
        self._refresh()

    def text(self, _):
        if self._ghz > 0:
            return "{:.1f}GHz {}%".format(self._ghz, self._load)
        return "{}%".format(self._load)

    def update(self):
        self._refresh()

    def state(self, _):
        if self._load >= self._critical:
            return "critical"
        if self._load >= self._warning:
            return "warning"
        return None

    def _refresh(self):
        self._load = round(psutil.cpu_percent(interval=None))
        try:
            current = psutil.cpu_freq().current
        except Exception:
            current = 0
        if not current:
            current = self._proc_cpu_mhz()
        self._ghz = current / 1000.0 if current else 0.0

    @staticmethod
    def _proc_cpu_mhz():
        try:
            with open("/proc/cpuinfo", "r") as f:
                values = [float(m.group(1)) for m in
                          (re.search(r"cpu MHz\s*:\s*([\d.]+)", line) for line in f) if m]
        except Exception:
            return 0.0
        return sum(values) / len(values) if values else 0.0
