#!/usr/bin/env python3
"""Graphical wallpaper chooser for the wallpaper-adaptive i3 setup.

The app scans the same folders as wallpaper.sh, shows thumbnails, and calls
wallpaper.sh with the selected image and brightness mode.  It is deliberately
a thin UI: wallpaper.sh remains responsible for setting feh, generating the
palette, and restarting i3.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path
from string import Template

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Pango", "1.0")

from gi.repository import Adw, Gdk, GdkPixbuf, Gio, GLib, Gtk, Pango  # noqa: E402

APP_ID = "org.dwn.Wallpaper"
HOME = Path.home()
SCRIPT_DIR = Path(__file__).resolve().parent
WALLPAPER_SH = SCRIPT_DIR / "wallpaper.sh"
THEME_ENV = HOME / ".config/i3/theme/colors.env"
MODE_FILE = HOME / ".config/i3/theme/mode"
STATE_FILE = HOME / ".cache/wallpaper-theme/current"
WALLPAPER_DIR_FILE = HOME / ".config/i3/theme/wallpaper-dir"
FEHBG = HOME / ".fehbg"
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
THUMB_WIDTH = 300
THUMB_HEIGHT = 169

DEFAULT_COLORS = {
    "BG": "#15181e",
    "BG_ALT": "#1e2229",
    "BG_HI": "#2a2e37",
    "FG": "#e5e5e6",
    "FG_DIM": "#9c9da1",
    "ACCENT": "#7e97c8",
    "ACCENT_ALT": "#9078ba",
    "ON_ACCENT": "#10141c",
    "SELECTION": "#343c4b",
}

CSS = Template("""
window {
    background-color: $BG;
    color: $FG;
}

headerbar {
    background-color: $BG_ALT;
    color: $FG;
}

scrolledwindow,
viewport,
flowbox {
    background-color: transparent;
}

.wallpaper-tile {
    background-color: $BG_ALT;
    border: 2px solid $BG_HI;
    border-radius: 14px;
    padding: 8px;
}

.wallpaper-tile:hover {
    border-color: $ACCENT_ALT;
}

.wallpaper-tile:selected {
    border-color: $ACCENT;
    background-color: $SELECTION;
}

.wallpaper-name {
    color: $FG;
    font-weight: 600;
}

.wallpaper-folder {
    color: $FG_DIM;
    font-size: 0.8em;
}

.folder-button {
    background-color: $BG_ALT;
    border: 1px solid $BG_HI;
    border-radius: 10px;
    padding: 7px 11px;
}

.folder-button:hover {
    background-color: $BG_HI;
    border-color: $ACCENT;
}

.folder-name {
    color: $FG;
    font-weight: 600;
}

.folder-count {
    color: $FG_DIM;
    font-size: 0.82em;
}

.location-bar {
    background-color: $BG_ALT;
    border-bottom: 1px solid $BG_HI;
}

.location-label {
    color: $FG_DIM;
}

.badge {
    background-color: $ACCENT;
    color: $ON_ACCENT;
    border-radius: 999px;
    padding: 2px 8px;
    font-size: 0.78em;
    font-weight: 700;
}

.badge-themed {
    background-color: $BG_HI;
    color: $FG_DIM;
    border-radius: 999px;
    padding: 2px 8px;
    font-size: 0.78em;
    font-weight: 700;
}

.footer {
    background-color: $BG_ALT;
    border-top: 1px solid $BG_HI;
}

.status-label {
    color: $FG_DIM;
}

.empty-title {
    color: $FG;
    font-size: 1.2em;
    font-weight: 700;
}

.empty-subtitle {
    color: $FG_DIM;
}

.empty-icon {
    color: $FG_DIM;
}

.apply-button {
    background-color: $ACCENT;
    color: $ON_ACCENT;
    border-radius: 8px;
    padding: 8px 18px;
    font-weight: 700;
}

.apply-button:hover {
    background-color: $ACCENT_ALT;
    color: $ON_ACCENT;
}

.apply-button:disabled {
    opacity: 0.45;
}
""")


def load_colors() -> dict[str, str]:
    colors = dict(DEFAULT_COLORS)
    try:
        for raw in THEME_ENV.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            colors[key.strip()] = value.strip().strip("'\"")
    except OSError:
        pass
    return colors


def texture_for_pixbuf(pixbuf: GdkPixbuf.Pixbuf) -> Gdk.Texture:
    """Convert a scaled GdkPixbuf without the deprecated GdkPixbuf API."""
    channels = pixbuf.get_n_channels()
    memory_format = (
        Gdk.MemoryFormat.R8G8B8A8
        if channels == 4
        else Gdk.MemoryFormat.R8G8B8
    )
    data = GLib.Bytes.new(pixbuf.get_pixels())
    return Gdk.MemoryTexture.new(
        pixbuf.get_width(),
        pixbuf.get_height(),
        memory_format,
        data,
        pixbuf.get_rowstride(),
    )


def read_mode() -> str:
    try:
        mode = MODE_FILE.read_text(encoding="utf-8").strip().lower()
        if mode in {"dark", "light", "auto"}:
            return mode
    except OSError:
        pass
    return "dark"


def read_state_wallpaper() -> Path | None:
    try:
        candidate = STATE_FILE.read_text(encoding="utf-8").strip()
        if candidate:
            path = Path(candidate)
            if path.is_file():
                return path.resolve()
    except OSError:
        pass
    return None


def read_fehbg_wallpaper() -> Path | None:
    try:
        match = re.search(
            r"""['"]([^'"]+\.(?:png|jpe?g|webp|bmp))['"]""",
            FEHBG.read_text(encoding="utf-8", errors="replace"),
            re.I,
        )
        if match and Path(match.group(1)).is_file():
            return Path(match.group(1)).resolve()
    except OSError:
        pass
    return None


def read_displayed_wallpaper() -> Path | None:
    """The wallpaper currently painted by feh, not necessarily the themed one."""
    return read_fehbg_wallpaper() or read_state_wallpaper()


def read_themed_wallpaper() -> Path | None:
    """The wallpaper whose palette is currently in the generated theme files."""
    return read_state_wallpaper() or read_fehbg_wallpaper()


def pretty_path(path: Path) -> str:
    try:
        return "~/" + str(path.relative_to(HOME))
    except ValueError:
        return str(path)


def wallpaper_dirs() -> list[Path]:
    candidates: list[Path] = []

    env_dir = os.environ.get("WALLPAPER_DIR")
    if env_dir:
        candidates.append(Path(env_dir).expanduser())

    try:
        first_line = WALLPAPER_DIR_FILE.read_text(encoding="utf-8").splitlines()[0]
        if first_line.strip():
            candidates.append(Path(first_line.strip()).expanduser())
    except (OSError, IndexError):
        pass

    candidates.extend(
        [HOME / ".config/wallpapers", HOME / "Pictures", HOME / "Downloads"]
    )

    result: list[Path] = []
    seen: set[Path] = set()
    for folder in candidates:
        try:
            folder = folder.resolve()
        except OSError:
            continue
        if folder.is_dir() and folder not in seen:
            seen.add(folder)
            result.append(folder)
    return result


def scan_wallpapers() -> list[Path]:
    paths: set[Path] = set()
    for folder in wallpaper_dirs():
        try:
            entries = sorted(folder.iterdir(), key=lambda p: p.name.lower())
        except OSError:
            continue
        for entry in entries:
            try:
                if entry.is_file() and entry.suffix.lower() in IMAGE_EXTS:
                    paths.add(entry.resolve())
            except OSError:
                continue

    return sorted(paths, key=lambda p: p.name.lower())


class WallpaperWindow(Adw.ApplicationWindow):
    def __init__(self, app: Adw.Application) -> None:
        super().__init__(application=app, title="Wallpaper")
        self.set_default_size(1040, 720)
        self.set_size_request(720, 480)

        self.current_path = read_displayed_wallpaper()
        self.themed_path = read_themed_wallpaper()
        default_dir = HOME / ".config/wallpapers"
        if not default_dir.is_dir():
            default_dir = next(
                (folder for folder in wallpaper_dirs() if folder.is_dir()),
                None,
            )
        self.current_dir: Path | None = default_dir
        self.browse_root: Path | None = default_dir
        self.folder_count = 0
        self.selected_path: Path | None = None
        self.extra_images: set[Path] = set()
        self.tiles: dict[Gtk.FlowBoxChild, Path] = {}
        self.current_badges: dict[Gtk.FlowBoxChild, Gtk.Label] = {}
        self.themed_badges: dict[Gtk.FlowBoxChild, Gtk.Label] = {}
        self.proc: subprocess.Popen[str] | None = None
        self.pending_theme_path: Path | None = None
        self.colors = load_colors()
        self.css_provider = Gtk.CssProvider()

        self._apply_color_scheme()
        self._install_css()
        self._build_ui()
        self.reload()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _apply_color_scheme(self) -> None:
        style_manager = Adw.StyleManager.get_default()
        mode = read_mode()
        if mode == "light":
            style_manager.set_color_scheme(Adw.ColorScheme.PREFER_LIGHT)
        elif mode == "dark":
            style_manager.set_color_scheme(Adw.ColorScheme.PREFER_DARK)
        else:
            style_manager.set_color_scheme(Adw.ColorScheme.DEFAULT)

    def _install_css(self) -> None:
        display = Gdk.Display.get_default()
        if display is None:
            return
        self.css_provider.load_from_data(CSS.substitute(self.colors).encode("utf-8"))
        Gtk.StyleContext.add_provider_for_display(
            display,
            self.css_provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )

    def _refresh_css(self) -> None:
        self.colors = load_colors()
        self.css_provider.load_from_data(CSS.substitute(self.colors).encode("utf-8"))

    def _build_ui(self) -> None:
        header = Adw.HeaderBar()
        self.window_title = Adw.WindowTitle(title="Wallpaper", subtitle="")
        header.set_title_widget(self.window_title)

        self.refresh_button = Gtk.Button.new_from_icon_name("view-refresh-symbolic")
        self.refresh_button.set_tooltip_text("Rescan wallpaper folders")
        self.refresh_button.connect("clicked", lambda *_: self.reload())
        header.pack_start(self.refresh_button)

        self.open_button = Gtk.Button.new_from_icon_name("folder-open-symbolic")
        self.open_button.set_tooltip_text("Choose an image from another folder")
        self.open_button.connect("clicked", self._on_open_image)
        header.pack_end(self.open_button)

        self.location_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.location_bar.add_css_class("location-bar")
        location_inner = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        location_inner.set_margin_top(7)
        location_inner.set_margin_bottom(7)
        location_inner.set_margin_start(16)
        location_inner.set_margin_end(16)
        self.location_bar.append(location_inner)

        self.up_button = Gtk.Button.new_from_icon_name("go-up-symbolic")
        self.up_button.set_tooltip_text("Up one level")
        self.up_button.set_sensitive(False)
        self.up_button.connect("clicked", lambda *_: self._go_up())
        location_inner.append(self.up_button)

        self.location_label = Gtk.Label(label="All wallpapers")
        self.location_label.set_xalign(0)
        self.location_label.set_hexpand(True)
        self.location_label.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        self.location_label.add_css_class("location-label")
        location_inner.append(self.location_label)

        self.folder_flow = Gtk.FlowBox()
        self.folder_flow.set_selection_mode(Gtk.SelectionMode.NONE)
        self.folder_flow.set_activate_on_single_click(True)
        self.folder_flow.set_homogeneous(False)
        self.folder_flow.set_min_children_per_line(1)
        self.folder_flow.set_max_children_per_line(6)
        self.folder_flow.set_column_spacing(8)
        self.folder_flow.set_row_spacing(8)
        self.folder_flow.set_margin_top(10)
        self.folder_flow.set_margin_bottom(2)
        self.folder_flow.set_margin_start(18)
        self.folder_flow.set_margin_end(18)
        self.folder_flow.set_valign(Gtk.Align.START)

        self.flow = Gtk.FlowBox()
        self.flow.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self.flow.set_activate_on_single_click(True)
        self.flow.set_homogeneous(True)
        self.flow.set_min_children_per_line(1)
        self.flow.set_max_children_per_line(6)
        self.flow.set_column_spacing(12)
        self.flow.set_row_spacing(12)
        self.flow.set_valign(Gtk.Align.START)
        self.flow.set_margin_top(18)
        self.flow.set_margin_bottom(18)
        self.flow.set_margin_start(18)
        self.flow.set_margin_end(18)
        self.flow.connect("selected-children-changed", self._on_selection_changed)
        self.flow.connect("child-activated", self._on_child_activated)

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scrolled.set_child(self.flow)
        scrolled.set_vexpand(True)

        self.empty_box = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=8,
            valign=Gtk.Align.CENTER,
            halign=Gtk.Align.CENTER,
        )
        empty_icon = Gtk.Image.new_from_icon_name("image-missing-symbolic")
        empty_icon.set_pixel_size(64)
        empty_icon.add_css_class("empty-icon")
        self.empty_title = Gtk.Label(label="No wallpapers found")
        self.empty_title.add_css_class("empty-title")
        self.empty_subtitle = Gtk.Label(
            label="Add images to ~/.config/wallpapers or use the folder button."
        )
        self.empty_subtitle.add_css_class("empty-subtitle")
        self.empty_subtitle.set_wrap(True)
        self.empty_subtitle.set_justify(Gtk.Justification.CENTER)
        self.empty_box.append(empty_icon)
        self.empty_box.append(self.empty_title)
        self.empty_box.append(self.empty_subtitle)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.add_named(scrolled, "grid")
        self.stack.add_named(self.empty_box, "empty")
        self.stack.set_vexpand(True)

        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        footer.add_css_class("footer")
        footer_inner = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        footer_inner.set_margin_top(12)
        footer_inner.set_margin_bottom(12)
        footer_inner.set_margin_start(16)
        footer_inner.set_margin_end(16)
        footer.append(footer_inner)

        mode_label = Gtk.Label(label="Theme mode")
        mode_label.add_css_class("status-label")
        footer_inner.append(mode_label)

        self.mode_dropdown = Gtk.DropDown.new_from_strings(["Dark", "Light", "Auto"])
        self.mode_dropdown.set_selected({"dark": 0, "light": 1, "auto": 2}[read_mode()])
        footer_inner.append(self.mode_dropdown)

        self.spinner = Gtk.Spinner()
        self.spinner.set_visible(False)
        footer_inner.append(self.spinner)

        self.status_label = Gtk.Label(label="")
        self.status_label.set_xalign(0)
        self.status_label.set_hexpand(True)
        self.status_label.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        self.status_label.add_css_class("status-label")
        footer_inner.append(self.status_label)

        self.apply_button = Gtk.Button(label="Apply Theme")
        self.apply_button.set_tooltip_text(
            "Generate the palette from the selected wallpaper and restart i3"
        )
        self.apply_button.add_css_class("apply-button")
        self.apply_button.set_sensitive(False)
        self.apply_button.connect("clicked", self._on_apply_clicked)
        footer_inner.append(self.apply_button)

        nav_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        nav_box.append(self.location_bar)
        nav_box.append(self.folder_flow)

        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        content.append(nav_box)
        content.append(self.stack)
        content.append(footer)

        toolbar_view = Adw.ToolbarView()
        toolbar_view.add_top_bar(header)
        toolbar_view.set_content(content)

        self.toast_overlay = Adw.ToastOverlay()
        self.toast_overlay.set_child(toolbar_view)
        self.set_content(self.toast_overlay)

    # ------------------------------------------------------------------
    # Wallpaper grid
    # ------------------------------------------------------------------

    def _images_in(self, folder: Path) -> set[Path]:
        try:
            entries = sorted(folder.iterdir(), key=lambda p: p.name.lower())
        except OSError:
            return set()
        paths: set[Path] = set()
        for entry in entries:
            try:
                if entry.is_file() and entry.suffix.lower() in IMAGE_EXTS:
                    paths.add(entry.resolve())
            except OSError:
                continue
        return paths

    def _folder_paths(self) -> list[Path]:
        if self.current_dir is None:
            return wallpaper_dirs()

        try:
            entries = sorted(
                self.current_dir.iterdir(), key=lambda p: p.name.lower()
            )
        except OSError:
            return []

        folders: list[Path] = []
        for entry in entries:
            if entry.name.startswith("."):
                continue
            try:
                if entry.is_dir():
                    folders.append(entry.resolve())
            except OSError:
                continue
        return folders

    def _collect_paths(self) -> list[Path]:
        if self.current_dir is None:
            paths = set(scan_wallpapers())
            for path in (self.current_path, self.themed_path):
                if path is not None and path.is_file():
                    paths.add(path)
        else:
            paths = self._images_in(self.current_dir)
            for path in (self.current_path, self.themed_path):
                if path is not None and path.parent == self.current_dir:
                    paths.add(path)

        paths.update(self.extra_images)
        return sorted(
            paths,
            key=lambda p: (p != self.current_path, p.name.lower()),
        )

    def _add_folder_tile(self, folder: Path) -> None:
        tile = Gtk.FlowBoxChild()
        count = len(self._images_in(folder))

        button = Gtk.Button()
        button.add_css_class("folder-button")
        button.set_tooltip_text(
            f"{pretty_path(folder)} — {count} wallpaper{'s' if count != 1 else ''}"
        )
        button.connect(
            "clicked", lambda *_args, target=folder: self._enter_folder(target)
        )

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        icon = Gtk.Image.new_from_icon_name("folder-symbolic")
        icon.set_pixel_size(22)
        row.append(icon)

        name = Gtk.Label(label=folder.name)
        name.set_xalign(0)
        name.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        name.set_max_width_chars(22)
        name.add_css_class("folder-name")
        row.append(name)

        count_label = Gtk.Label(label=str(count))
        count_label.add_css_class("folder-count")
        row.append(count_label)

        button.set_child(row)
        tile.set_child(button)
        self.folder_flow.append(tile)

    def _rebuild_folders(self) -> None:
        self.folder_flow.remove_all()
        folders = self._folder_paths()
        for folder in folders:
            self._add_folder_tile(folder)
        self.folder_count = len(folders)
        self.folder_flow.set_visible(bool(folders))

    def _update_location(self) -> None:
        if self.current_dir is None:
            self.location_label.set_text("All wallpapers")
            self.location_label.set_tooltip_text("All configured wallpaper folders")
            self.up_button.set_tooltip_text("Up one level")
        else:
            self.location_label.set_text(pretty_path(self.current_dir))
            self.location_label.set_tooltip_text(str(self.current_dir))
            at_root = (
                self.browse_root is not None
                and self.current_dir == self.browse_root
            )
            self.up_button.set_tooltip_text(
                "Already at the wallpaper folder" if at_root else "Up one level"
            )
        can_go_up = (
            self.current_dir is not None
            and self.browse_root is not None
            and self.current_dir != self.browse_root
            and self.proc is None
        )
        self.up_button.set_sensitive(can_go_up)

    def _enter_folder(self, folder: Path) -> None:
        if self.proc is not None:
            return
        if self.current_dir is None:
            self.browse_root = folder
        elif self.browse_root is None:
            self.browse_root = self.current_dir
        self.current_dir = folder
        self.selected_path = None
        self.reload()

    def _go_up(self) -> None:
        if (
            self.current_dir is None
            or self.browse_root is None
            or self.current_dir == self.browse_root
            or self.proc is not None
        ):
            return
        self.current_dir = self.current_dir.parent
        self.selected_path = None
        self.reload()

    def _add_tile(self, path: Path) -> None:
        tile = Gtk.FlowBoxChild()
        tile.add_css_class("wallpaper-tile")
        tile.set_tooltip_text(str(path))
        self.tiles[tile] = path

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
        card.set_margin_top(6)
        card.set_margin_bottom(6)
        card.set_margin_start(6)
        card.set_margin_end(6)

        try:
            pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(
                str(path), THUMB_WIDTH, THUMB_HEIGHT, True
            )
            texture = texture_for_pixbuf(pixbuf)
            picture = Gtk.Picture.new_for_paintable(texture)
            picture.set_content_fit(Gtk.ContentFit.COVER)
            picture.set_can_shrink(True)
            picture.set_size_request(THUMB_WIDTH, THUMB_HEIGHT)
            thumb = picture
        except GLib.Error:
            thumb = Gtk.Image.new_from_icon_name("image-missing-symbolic")
            thumb.set_pixel_size(64)
            thumb.set_size_request(THUMB_WIDTH, THUMB_HEIGHT)
        card.append(thumb)

        name_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        name = Gtk.Label(label=path.name)
        name.set_xalign(0)
        name.set_hexpand(True)
        name.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        name.set_max_width_chars(30)
        name.add_css_class("wallpaper-name")
        name_row.append(name)

        current_badge = Gtk.Label(label="Current")
        current_badge.add_css_class("badge")
        current_badge.set_visible(path == self.current_path)
        name_row.append(current_badge)
        self.current_badges[tile] = current_badge

        themed_badge = Gtk.Label(label="Themed")
        themed_badge.add_css_class("badge-themed")
        themed_badge.set_visible(
            path == self.themed_path and path != self.current_path
        )
        name_row.append(themed_badge)
        self.themed_badges[tile] = themed_badge

        card.append(name_row)

        folder_label = Gtk.Label(label=pretty_path(path.parent))
        folder_label.set_xalign(0)
        folder_label.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        folder_label.add_css_class("wallpaper-folder")
        card.append(folder_label)

        tile.set_child(card)
        self.flow.append(tile)

    def reload(self, select: Path | None = None) -> None:
        target = select or self.selected_path or self.current_path

        if self.current_dir is not None and not self.current_dir.is_dir():
            self.current_dir = None
            self.browse_root = None

        self.flow.remove_all()
        self.tiles.clear()
        self.current_badges.clear()
        self.themed_badges.clear()
        self.selected_path = None

        paths = self._collect_paths()
        for path in paths:
            self._add_tile(path)

        self._rebuild_folders()
        self._update_location()
        self._update_title()
        self.stack.set_visible_child_name("grid" if paths else "empty")

        if self.current_dir is None:
            self.empty_title.set_text("No wallpapers found")
            self.empty_subtitle.set_text(
                "Add images to ~/.config/wallpapers or use the folder button."
            )
        else:
            self.empty_title.set_text("No wallpapers in this folder")
            self.empty_subtitle.set_text(
                "Choose a subfolder above or use the folder button."
            )

        if target is not None:
            for tile, path in self.tiles.items():
                if path == target:
                    self.flow.select_child(tile)
                    break

        if self.selected_path is None and self.tiles:
            self.flow.select_child(next(iter(self.tiles)))

        self._update_apply_sensitivity()
        if self.selected_path is None:
            self.status_label.set_text("Select a wallpaper")

    def _update_title(self) -> None:
        count = len(self.tiles)
        parts: list[str] = []
        if count:
            parts.append(f"{count} wallpaper{'s' if count != 1 else ''}")
        if self.folder_count:
            parts.append(f"{self.folder_count} folder{'s' if self.folder_count != 1 else ''}")
        subtitle = " · ".join(parts) if parts else "No images or folders"
        if (
            self.current_path is not None
            and self.themed_path is not None
            and self.current_path != self.themed_path
        ):
            subtitle += " · theme not applied"
        self.window_title.set_subtitle(subtitle)

    def _refresh_badges(self) -> None:
        for tile, path in self.tiles.items():
            current_badge = self.current_badges.get(tile)
            if current_badge is not None:
                current_badge.set_visible(path == self.current_path)
            themed_badge = self.themed_badges.get(tile)
            if themed_badge is not None:
                themed_badge.set_visible(
                    path == self.themed_path and path != self.current_path
                )
        self._update_title()

    def _mark_theme_applied(self, path: Path) -> None:
        self.current_path = path
        self.themed_path = path
        self._refresh_badges()
        self._refresh_css()
        self._apply_color_scheme()

    def _set_wallpaper(self, path: Path) -> None:
        """Change the displayed wallpaper only; do not regenerate the theme."""
        if self.proc is not None:
            self.status_label.set_text("Wait for the theme to finish applying")
            return
        if not path.is_file():
            self.status_label.set_text("That wallpaper is no longer available")
            return
        if path == self.current_path:
            self.status_label.set_text(f"{path.name} is already the wallpaper")
            return

        argv = ["feh", "--bg-fill", str(path)]
        if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE") or os.environ.get("WAYLAND_DISPLAY"):
            # Preview on Hyprland through hyprpaper; no theme regeneration here.
            argv = ["hyprctl", "hyprpaper", "wallpaper", f",{path}"]

        try:
            subprocess.run(
                argv,
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=15,
            )
        except FileNotFoundError:
            self.status_label.set_text("wallpaper tool is not installed")
            self._toast("Could not set wallpaper: missing tool")
            return
        except subprocess.TimeoutExpired:
            self.status_label.set_text("wallpaper tool timed out")
            self._toast("Could not set wallpaper")
            return
        except subprocess.CalledProcessError as exc:
            message = (exc.stderr or exc.stdout or "command failed").strip()
            if message:
                message = message.splitlines()[-1]
            self.status_label.set_text(message)
            self._toast("Could not set wallpaper")
            return

        self.current_path = path
        self.selected_path = path
        self._refresh_badges()
        self.status_label.set_text(
            f"Wallpaper set: {path.name} (theme unchanged)"
        )

    def _on_selection_changed(self, flow: Gtk.FlowBox) -> None:
        selected = flow.get_selected_children()
        self.selected_path = self.tiles.get(selected[0]) if selected else None
        if self.selected_path is not None:
            self.status_label.set_text(self.selected_path.name)
        else:
            self.status_label.set_text("Select a wallpaper")
        self._update_apply_sensitivity()

    def _on_child_activated(self, _flow: Gtk.FlowBox, child: Gtk.FlowBoxChild) -> None:
        path = self.tiles.get(child)
        if path is not None:
            self.selected_path = path
            self._set_wallpaper(path)

    def _update_apply_sensitivity(self) -> None:
        self.apply_button.set_sensitive(
            self.selected_path is not None and self.proc is None
        )

    def _set_busy(self, busy: bool) -> None:
        self.flow.set_sensitive(not busy)
        self.folder_flow.set_sensitive(not busy)
        self.up_button.set_sensitive(
            not busy
            and self.current_dir is not None
            and self.browse_root is not None
            and self.current_dir != self.browse_root
        )
        self.mode_dropdown.set_sensitive(not busy)
        self.refresh_button.set_sensitive(not busy)
        self.open_button.set_sensitive(not busy)
        self.spinner.set_visible(busy)
        if busy:
            self.spinner.start()
        else:
            self.spinner.stop()
        self._update_apply_sensitivity()

    # ------------------------------------------------------------------
    # Applying
    # ------------------------------------------------------------------

    def _on_apply_clicked(self, _button: Gtk.Button) -> None:
        self._apply_theme()

    def _apply_theme(self) -> None:
        if self.selected_path is None or self.proc is not None:
            return

        self.pending_theme_path = self.selected_path
        mode = ("dark", "light", "auto")[self.mode_dropdown.get_selected()]
        argv = [
            str(WALLPAPER_SH),
            f"--{mode}",
            str(self.pending_theme_path),
        ]
        try:
            self.proc = subprocess.Popen(
                argv,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
        except OSError as exc:
            self.pending_theme_path = None
            self._toast(f"Could not run wallpaper.sh: {exc}")
            self.status_label.set_text("Could not run wallpaper.sh")
            return

        self.status_label.set_text("Applying theme…")
        self._set_busy(True)
        GLib.timeout_add(200, self._poll_theme)

    def _poll_theme(self) -> bool:
        if self.proc is None:
            return False
        if self.proc.poll() is None:
            return True

        stdout, stderr = self.proc.communicate()
        returncode = self.proc.returncode
        applied_path = self.pending_theme_path
        self.proc = None
        self.pending_theme_path = None
        self._set_busy(False)

        if returncode == 0 and applied_path is not None:
            self._mark_theme_applied(applied_path)
            self.status_label.set_text(f"Theme applied: {applied_path.name}")
            self._toast("Theme applied")
        elif returncode != 0:
            message = (stderr or stdout or "wallpaper.sh failed").strip()
            if message:
                message = message.splitlines()[-1]
            self.status_label.set_text(message)
            self._toast("Could not apply theme")
        return False

    def _toast(self, message: str) -> None:
        toast = Adw.Toast.new(message)
        toast.set_timeout(2)
        self.toast_overlay.add_toast(toast)

    # ------------------------------------------------------------------
    # File chooser
    # ------------------------------------------------------------------

    def _on_open_image(self, _button: Gtk.Button) -> None:
        dialog = Gtk.FileDialog()
        dialog.set_title("Choose a wallpaper")
        dialog.set_modal(True)
        self._file_dialog = dialog

        image_filter = Gtk.FileFilter()
        image_filter.set_name("Image files")
        for mime in (
            "image/png",
            "image/jpeg",
            "image/webp",
            "image/bmp",
        ):
            image_filter.add_mime_type(mime)
        for ext in sorted(IMAGE_EXTS):
            image_filter.add_pattern(f"*{ext}")

        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(image_filter)
        dialog.set_filters(filters)
        dialog.set_default_filter(image_filter)
        dialog.open(self, None, self._on_open_image_done)

    def _on_open_image_done(
        self, dialog: Gtk.FileDialog, result: Gio.AsyncResult
    ) -> None:
        try:
            file = dialog.open_finish(result)
        except GLib.Error as exc:
            if exc.matches(Gtk.DialogError.quark(), Gtk.DialogError.DISMISSED):
                return
            self._toast(f"Could not open file: {exc.message}")
            return

        if file is None:
            return
        path_str = file.get_path()
        if not path_str:
            return
        path = Path(path_str).resolve()
        if not path.is_file():
            return

        self.extra_images.add(path)
        self.reload(select=path)
        self._set_wallpaper(path)


class WallpaperApp(Adw.Application):
    def __init__(self) -> None:
        super().__init__(
            application_id=APP_ID,
            flags=Gio.ApplicationFlags.FLAGS_NONE,
        )
        self.window: WallpaperWindow | None = None

    def do_activate(self) -> None:
        if self.window is None:
            self.window = WallpaperWindow(self)
        self.window.present()


def main() -> int:
    GLib.set_application_name("Wallpaper")
    GLib.set_prgname("wallpaper-gui")
    Gtk.Window.set_default_icon_name("preferences-desktop-wallpaper")
    app = WallpaperApp()
    return app.run(sys.argv)


if __name__ == "__main__":
    raise SystemExit(main())
