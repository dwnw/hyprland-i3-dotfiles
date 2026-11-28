# pylint: disable=C0111,R0903
"""A standalone separator block for the status bar."""

import core.module
import core.widget


class Module(core.module.Module):
    def __init__(self, config, theme):
        super().__init__(config, theme, core.widget.Widget("|"))
