#!/usr/bin/env python3
"""Custom i3bar workspace buttons with application icons.

Implements the i3bar workspace-buttons protocol:
https://i3wm.org/docs/i3bar-workspace-protocol.html

The real workspace id is kept in the `id` field, so clicking a button still
switches to the workspace even though `name` is modified for display.
"""

import json
import re

import i3ipc

APP_ICONS = [
    (r"firefox|librewolf|waterfox|zen", "\uf269"),
    (r"chrome|chromium|brave|vivaldi|microsoft-edge|edge", "\uf268"),
    (r"alacritty|kitty|wezterm|foot|termite|urxvt|xterm|st-", "\uf120"),
    (r"code|vscodium|codium", "\uf121"),
    (r"nemo|nautilus|thunar|dolphin|pcmanfm|spacefm", "\uf07b"),
    (r"gimp|krita|inkscape|pinta", "\uf1fc"),
    (r"vlc|mpv|mplayer|totem|celluloid|haruna", "\uf03d"),
    (r"spotify|audacious|rhythmbox|clementine|cmus|mpd", "\uf001"),
    (r"telegram|signal|discord|slack|element|whatsapp", "\uf075"),
    (r"thunderbird|evolution|geary|mail", "\uf0e0"),
    (r"steam|heroic|lutris", "\uf1b6"),
    (r"zathura|evince|okular|\bpdf\b", "\uf1c1"),
    (r"libreoffice|soffice|onlyoffice", "\uf15b"),
    (r"gparted|gnome-disks|partitionmanager", "\uf0a0"),
    (r"pavucontrol|alsamixer|pulseaudio", "\uf028"),
    (r"settings|gnome-control-center|xfce4-settings", "\uf013"),
    (r"eog|feh|gthumb|imv|viewer|\bimage\b", "\uf03e"),
    (r"qbittorrent|transmission|deluge", "\uf0ed"),
    (r"file-roller|ark|xarchiver", "\uf1c6"),
    (r"qutebrowser|falkon|epiphany", "\uf0ac"),
    (r"keepassxc|keepass", "\uf023"),
    (r"virt-manager|virt-viewer", "\uf233"),
    (r"scrcpy", "\uf10b"),
    (r"gedit|kate|mousepad|geany|sublime|text editor|\bfile\b", "\uf15b"),
]
UNKNOWN_ICON = "\uf2d0"
ICON_ORDER = {icon: index for index, (_, icon) in enumerate(APP_ICONS)}

I3 = i3ipc.Connection()


def icon_for(haystack):
    haystack = haystack.lower()
    for pattern, icon in APP_ICONS:
        if re.search(pattern, haystack):
            return icon
    return UNKNOWN_ICON


def build():
    tree = I3.get_tree()
    cons = {con.id: con for con in tree.workspaces()}
    workspaces = sorted(
        I3.get_workspaces(),
        key=lambda ws: (0, ws.num) if ws.num is not None and ws.num >= 0
        else (1, str(ws.name)),
    )

    buttons = []
    for ws in workspaces:
        con = cons.get(ws.ipc_data.get("id"))
        icons = []
        if con is not None:
            for leaf in con.leaves():
                haystack = " ".join(
                    filter(None, [leaf.window_class, leaf.window_instance, leaf.name])
                )
                icon = icon_for(haystack)
                if icon not in icons:
                    icons.append(icon)
        icons.sort(key=lambda icon: ICON_ORDER.get(icon, 999))

        label = str(ws.num) if ws.num is not None and ws.num >= 0 else ws.name
        name = label + ":"
        if icons:
            name += " " + " ".join(icons)
        # Two non-breaking spaces give each workspace button breathing room;
        # regular trailing spaces are trimmed by the renderer.
        name += "\u00a0\u00a0"

        buttons.append({
            "id": ws.ipc_data.get("id"),
            "num": ws.num,
            "name": name,
            "visible": bool(ws.visible),
            "focused": bool(ws.focused),
            "urgent": bool(ws.urgent),
            "output": ws.output,
        })
    return buttons


def emit(*_):
    try:
        line = json.dumps(build(), separators=(",", ":"))
    except Exception:
        return
    print(line, flush=True)


def main():
    emit()
    I3.on("workspace", lambda _i3, _event: emit())
    I3.on("window", lambda _i3, _event: emit())
    I3.on("output", lambda _i3, _event: emit())
    I3.main()


if __name__ == "__main__":
    main()
