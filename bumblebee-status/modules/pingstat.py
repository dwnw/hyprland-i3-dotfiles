# pylint: disable=C0111,R0903
"""Network latency (ping) for the bottom bar."""

import re
import subprocess

import core.decorators
import core.module
import core.widget

class Module(core.module.Module):
    @core.decorators.every(seconds=5)
    def __init__(self, config, theme):
        super().__init__(config, theme, core.widget.Widget(self.text))
        self.background = True
        self._host = self.parameter("host", "1.1.1.1")
        self._warning = float(self.parameter("warning", 100))
        self._critical = float(self.parameter("critical", 250))
        self._latency = None
        self._text = "--"
        self._state = "bad"
        self._refresh()

    def text(self, _):
        return self._text

    def state(self, _):
        if self._state == "bad":
            return "critical"
        if self._latency is not None:
            if self._latency >= self._critical:
                return "critical"
            if self._latency >= self._warning:
                return "warning"
        return None

    def update(self):
        self._refresh()

    def _refresh(self):
        try:
            output = subprocess.check_output(
                ["ping", "-c", "1", "-W", "1", self._host],
                text=True, stderr=subprocess.DEVNULL, timeout=2,
            )
        except Exception:
            self._latency = None
            self._text = "--"
            self._state = "bad"
            return

        match = re.search(r"time[=<]\s*([\d.]+)\s*ms", output)
        if not match:
            match = re.search(r"rtt [^=]*=\s*([\d.]+)/", output)
        if not match:
            self._latency = None
            self._text = "--"
            self._state = "bad"
            return

        latency = float(match.group(1))
        self._latency = latency
        self._text = "{:.0f}ms".format(latency)
        self._state = "ok"
