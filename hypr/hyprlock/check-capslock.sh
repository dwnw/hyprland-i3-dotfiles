#!/bin/sh
# Print a warning while Caps Lock is active (used by hyprlock).
hyprctl devices -j 2>/dev/null | python3 -c '
import json, sys
try:
    data = json.load(sys.stdin)
except Exception:
    sys.exit(0)
if any(k.get("capsLock") for k in data.get("keyboards", [])):
    print("Caps Lock ON")
'
