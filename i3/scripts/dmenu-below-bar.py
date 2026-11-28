#!/usr/bin/env python3
"""Move an override-redirect dmenu window below the top i3bar.

The installed dmenu build does not support -y, so this helper watches the X11
root window for dmenu's window and repositions it once it has mapped.
"""

import sys
import time

from Xlib import X, display

TOP_OFFSET = int(sys.argv[1]) if len(sys.argv) > 1 else 25


def find_dmenu(root):
    for window in root.query_tree().children:
        try:
            attrs = window.get_attributes()
            if not attrs.override_redirect or attrs.map_state != X.IsViewable:
                continue
            wm_class = window.get_wm_class()
            if wm_class and any(name.lower() == "dmenu" for name in wm_class if name):
                return window
        except Exception:
            continue
    return None


def main():
    screen = display.Display()
    root = screen.screen().root
    while True:
        window = find_dmenu(root)
        if window is not None:
            try:
                if window.get_geometry().y != TOP_OFFSET:
                    window.configure(y=TOP_OFFSET)
                    screen.sync()
            except Exception:
                pass
        time.sleep(0.02)


if __name__ == "__main__":
    raise SystemExit(main())
