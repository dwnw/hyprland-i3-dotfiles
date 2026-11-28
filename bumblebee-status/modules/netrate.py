# pylint: disable=C0111,R0903
"""Shows rounded network download/upload rates for the default interface."""

import time

import netifaces
import psutil

import core.module
import core.widget

import util.format


class Module(core.module.Module):
    def __init__(self, config, theme):
        widgets = [
            core.widget.Widget(name="netrate.rx", full_text=self.rx),
            core.widget.Widget(name="netrate.tx", full_text=self.tx),
        ]
        super().__init__(config, theme, widgets)
        self._rx = "0B"
        self._tx = "0B"
        self._previous = None
        self._previous_time = None
        self._interface = None
        self._refresh()

    def rx(self, _):
        return self._rx

    def tx(self, _):
        return self._tx

    def state(self, widget):
        return "rx" if widget.name.endswith(".rx") else "tx"

    def update(self):
        self._refresh()

    def _refresh(self):
        interface = self._default_interface()
        counters = psutil.net_io_counters(pernic=True).get(interface)
        now = time.monotonic()

        if interface != self._interface:
            self._previous = None
            self._interface = interface

        if counters is not None and self._previous is not None and self._previous_time is not None:
            seconds = max(now - self._previous_time, 0.001)
            rx_rate = (counters.bytes_recv - self._previous.bytes_recv) / seconds
            tx_rate = (counters.bytes_sent - self._previous.bytes_sent) / seconds
            self._rx = self._format(rx_rate)
            self._tx = self._format(tx_rate)
        else:
            self._rx = "0B"
            self._tx = "0B"

        self._previous = counters
        self._previous_time = now

    @staticmethod
    def _format(rate):
        # SI units keep the suffix short: B, KB, MB, GB, TB.
        return util.format.byte(max(rate, 0), "{:.0f}", sys="SI")

    @staticmethod
    def _default_interface():
        try:
            return netifaces.gateways()["default"][netifaces.AF_INET][1]
        except Exception:
            return None
