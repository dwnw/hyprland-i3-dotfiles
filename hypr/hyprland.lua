-- Hyprland config ported from the i3wm setup.
-- Palette comes from ~/.config/i3/scripts/theme.py (wallpaper-adaptive).
-- Layout/look and keybinds mirror ~/.config/i3/config as closely as the
-- compositor allows; differences are noted inline.

local ok_theme, theme = pcall(require, "colors")
if not ok_theme or type(theme) ~= "table" then
    theme = {
        bg = "rgba(1c1122ff)",
        bg_alt = "rgba(27192eff)",
        bg_hi = "rgba(34243dff)",
        fg = "rgba(e6e3e8ff)",
        fg_dim = "rgba(a095a7ff)",
        accent = "rgba(a15cebff)",
        accent_alt = "rgba(ca6892ff)",
        on_accent = "rgba(10141cff)",
        selection = "rgba(452b54ff)",
        good = "rgba(5ede9eff)",
        warning = "rgba(e4b86cff)",
        urgent = "rgba(d75b6cff)",
        shadow = "rgba(a15cebb3)",
    }
end

local terminal = "kitty"
local fileManager = "dolphin"
local menu = "rofi -show drun -show-icons -theme ~/.config/rofi/wallpaper.rasi"

------------------
---- MONITORS ----
------------------
-- i3 used 1920x1080 with no scaling; "auto" scale gave 1.5, so pin it to 1.
hl.monitor({
    output   = "",
    mode     = "preferred",
    position = "auto",
    scale    = 1,
})

-- External screen clamps to the laptop panel: mode/resolution/refresh are
-- inherited from eDP-1, so "preferred" here is only a fallback hint.
hl.monitor({
    output   = "HDMI-A-2",
    mode     = "preferred",
    position = "auto",
    scale    = 1,
    mirror   = "eDP-1",
})

-------------------------------
---- ENVIRONMENT VARIABLES ----
-------------------------------
hl.env("XCURSOR_SIZE", "24")
hl.env("HYPRCURSOR_SIZE", "24")
hl.env("QT_QPA_PLATFORM", "wayland")
hl.env("QT_WAYLAND_DISABLE_WINDOWDECORATION", "1")
hl.env("GDK_BACKEND", "wayland,x11")
hl.env("XDG_CURRENT_DESKTOP", "Hyprland")
hl.env("XDG_SESSION_TYPE", "wayland")
hl.env("XDG_SESSION_DESKTOP", "Hyprland")

-------------------
---- AUTOSTART ----
-------------------
-- Runs the startup script (theme + hyprpaper + waybar + mako + polkit agent).
hl.on("hyprland.start", function()
    hl.exec_cmd("~/.config/hypr/scripts/startup.sh")
end)

-----------------------
---- LOOK AND FEEL ----
-----------------------
-- i3-style look: tight inner gaps, larger screen margin, square corners,
-- thin flat borders, subtle dim/shadow, expressive animations.
hl.config({
    general = {
        gaps_in     = 3,
        gaps_out    = 7,
        border_size = 2,

        col = {
            active_border   = theme.accent,
            inactive_border = theme.bg_hi,
        },

        resize_on_border = true,
        allow_tearing    = false,
        no_focus_fallback = true,
        layout           = "dwindle",

        snap = {
            enabled      = true,
            window_gap   = 4,
            monitor_gap  = 5,
            respect_gaps = true,
        },
    },

    decoration = {
        rounding       = 0,
        rounding_power = 1,

        active_opacity   = 0.9,
        inactive_opacity = 0.8,

        shadow = {
            enabled      = true,
            range        = 20,
            offset       = { 0, 2 },
            render_power = 4,
            color        = "rgba(00000020)",
        },

        blur = {
            enabled                  = true,
            xray                     = true,
            special                  = false,
            new_optimizations        = true,
            size                     = 3,
            passes                   = 1,
            brightness               = 1,
            noise                    = 0,
            contrast                 = 1.0,
            vibrancy                 = 0.05,
            vibrancy_darkness        = 0.0,
            popups                   = false,
            popups_ignorealpha       = 0.6,
            input_methods            = true,
            input_methods_ignorealpha = 0.8,
        },

        dim_inactive = true,
        dim_strength = 0.05,
        dim_special  = 0.2,
    },

    dwindle = {
        preserve_split = true,
        smart_split    = false,
        smart_resizing = false,
    },

    master = {
        new_status = "master",
    },

    group = {
        -- Pure tiling setup: no groups/tabs at all.
        auto_group = false,
        groupbar = {
            enabled = false,
        },
    },

    animations = {
        enabled = true,
    },

    misc = {
        force_default_wallpaper = 0,
        disable_hyprland_logo   = true,
        disable_splash_rendering = true,
        focus_on_activate       = true,
        animate_manual_resizes  = false,
        animate_mouse_windowdragging = false,
        on_focus_under_fullscreen = 2,
        allow_session_lock_restore = true,
        session_lock_xray = true,
        initial_workspace_tracking = false,
        mouse_move_enables_dpms = true,
        key_press_enables_dpms = true,
    },

    xwayland = {
        force_zero_scaling = true,
    },
})

-- end-4 (illogical-impulse) animation curves
hl.curve("expressiveFastSpatial", { type = "bezier", points = { { 0.42, 1.67 }, { 0.21, 0.90 } } })
hl.curve("expressiveSlowSpatial", { type = "bezier", points = { { 0.39, 1.29 }, { 0.35, 0.98 } } })
hl.curve("expressiveDefaultSpatial", { type = "bezier", points = { { 0.38, 1.21 }, { 0.22, 1.00 } } })
hl.curve("emphasizedDecel", { type = "bezier", points = { { 0.05, 0.7 }, { 0.1, 1 } } })
hl.curve("emphasizedAccel", { type = "bezier", points = { { 0.3, 0 }, { 0.8, 0.15 } } })
hl.curve("standardDecel", { type = "bezier", points = { { 0, 0 }, { 0, 1 } } })
hl.curve("menu_decel", { type = "bezier", points = { { 0.1, 1 }, { 0, 1 } } })
hl.curve("menu_accel", { type = "bezier", points = { { 0.52, 0.03 }, { 0.72, 0.08 } } })
hl.curve("stall", { type = "bezier", points = { { 1, -0.1 }, { 0.7, 0.85 } } })

-- windows
hl.animation({ leaf = "windowsIn", enabled = true, speed = 3, bezier = "emphasizedDecel", style = "popin 80%" })
hl.animation({ leaf = "fadeIn", enabled = true, speed = 3, bezier = "emphasizedDecel" })
hl.animation({ leaf = "windowsOut", enabled = true, speed = 2, bezier = "emphasizedDecel", style = "popin 90%" })
hl.animation({ leaf = "fadeOut", enabled = true, speed = 2, bezier = "emphasizedDecel" })
hl.animation({ leaf = "windowsMove", enabled = true, speed = 3, bezier = "emphasizedDecel", style = "slide" })
hl.animation({ leaf = "border", enabled = true, speed = 10, bezier = "emphasizedDecel" })

-- layers
hl.animation({ leaf = "layersIn", enabled = true, speed = 2.7, bezier = "emphasizedDecel", style = "popin 93%" })
hl.animation({ leaf = "layersOut", enabled = true, speed = 2.4, bezier = "menu_accel", style = "popin 94%" })
hl.animation({ leaf = "fadeLayersIn", enabled = true, speed = 0.5, bezier = "menu_decel" })
hl.animation({ leaf = "fadeLayersOut", enabled = true, speed = 2.7, bezier = "stall" })

-- workspaces
hl.animation({ leaf = "workspaces", enabled = true, speed = 7, bezier = "menu_decel", style = "slide" })
hl.animation({ leaf = "specialWorkspaceIn", enabled = true, speed = 2.8, bezier = "emphasizedDecel", style = "slidevert" })
hl.animation({ leaf = "specialWorkspaceOut", enabled = true, speed = 1.2, bezier = "emphasizedAccel", style = "slidevert" })

-- zoom
hl.animation({ leaf = "zoomFactor", enabled = true, speed = 3, bezier = "standardDecel" })

---------------
---- INPUT ----
---------------
hl.config({
    input = {
        kb_layout  = "us",
        follow_mouse = 1,
        sensitivity = 0,
        -- 1:1 raw pointer movement: no libinput acceleration curve.
        -- sensitivity stays at 0 so the speed itself is unchanged.
        accel_profile = "flat",

        -- i3: exec xset r rate 300 50
        repeat_delay = 300,
        repeat_rate  = 50,

        touchpad = {
            natural_scroll = false,
        },
    },
})

hl.gesture({
    fingers   = 3,
    direction = "horizontal",
    action    = "workspace",
})

--------------------------------
---- WORKSPACE PERSISTENCE ----
--------------------------------
-- i3 only shows workspaces that exist, so no persistent workspace rules.

---------------------
---- KEYBINDINGS ----
---------------------
local mainMod = "SUPER"

-- Applications (Q/Return: kitty, Shift+Return: file manager)
hl.bind(mainMod .. " + Q",            hl.dsp.exec_cmd(terminal))
hl.bind(mainMod .. " + Return",       hl.dsp.exec_cmd(terminal))
hl.bind(mainMod .. " + SHIFT + Return", hl.dsp.exec_cmd(fileManager))
hl.bind("CONTROL + ALT + U",          hl.dsp.exec_cmd("pavucontrol"))

-- i3: $mod+d dmenu_run
hl.bind(mainMod .. " + D", hl.dsp.exec_cmd(menu))

-- Window management (C: close, F: fullscreen)
hl.bind(mainMod .. " + C",             hl.dsp.window.close())
hl.bind(mainMod .. " + F",             hl.dsp.window.fullscreen({ action = "toggle" }))
-- SUPER+V: toggle floating. Tiled -> floating also shrinks to a comfortable
-- size and centers it (Hyprland otherwise floats at the full tile geometry).
-- Floating -> tiled needs no restore; the layout re-tiles it.
--
-- The float dispatch only lands after the current batch, so the size fix is
-- applied from the window.update_state event it causes, once per press.
local float_size = { w = 0.60, h = 0.70 }

local function shrink_floating(window)
    local monitor = window.monitor or hl.get_active_monitor()
    if not monitor then return end

    hl.dispatch(hl.dsp.window.resize({
        x      = math.floor(monitor.width * float_size.w),
        y      = math.floor(monitor.height * float_size.h),
        window = window,
    }))
    hl.dispatch(hl.dsp.window.center({ window = window }))
end

hl.bind(mainMod .. " + V", function()
    local window = hl.get_active_window()
    if not window then return end

    if window.floating then
        hl.dispatch(hl.dsp.window.float({ action = "toggle", window = window }))
        return
    end

    local address = window.address
    local sub
    sub = hl.on("window.update_state", function(updated, changes)
        if not updated or updated.address ~= address then return end
        if not changes.float or not updated.floating then return end
        sub:remove()
        shrink_floating(updated)
    end)

    hl.dispatch(hl.dsp.window.float({ action = "toggle", window = window }))
end, { description = "Toggle floating, shrinking when it floats" })
hl.bind(mainMod .. " + P",             hl.dsp.window.pseudo())

-- i3 layouts: h/e toggle split. V is floating now; stacking/tabbed are not mapped.
hl.bind(mainMod .. " + H", hl.dsp.layout("togglesplit"))
hl.bind(mainMod .. " + E", hl.dsp.layout("togglesplit"))

-- i3: $mod+space focus mode_toggle (tiled <-> floating)
hl.bind(mainMod .. " + space", function()
    local window = hl.get_active_window()
    if not window then return end
    hl.dispatch(hl.dsp.window.cycle_next({
        floating = not window.floating,
        tiled    = window.floating,
    }))
end)

-- Focus: i3 uses j/k/l/; (vim keys) plus arrow keys.
hl.bind(mainMod .. " + left",  hl.dsp.focus({ direction = "left" }))
hl.bind(mainMod .. " + right", hl.dsp.focus({ direction = "right" }))
hl.bind(mainMod .. " + up",    hl.dsp.focus({ direction = "up" }))
hl.bind(mainMod .. " + down",  hl.dsp.focus({ direction = "down" }))
hl.bind(mainMod .. " + J", hl.dsp.focus({ direction = "left" }))
hl.bind(mainMod .. " + semicolon", hl.dsp.focus({ direction = "right" }))
-- L is the lock shortcut now; use the Up arrow for vim-style focus-up.
hl.bind(mainMod .. " + K", hl.dsp.focus({ direction = "down" }))

-- Move windows: i3 $mod+Shift+direction and $mod+Shift+vim keys.
hl.bind(mainMod .. " + SHIFT + left",  hl.dsp.window.move({ direction = "left" }))
hl.bind(mainMod .. " + SHIFT + right", hl.dsp.window.move({ direction = "right" }))
hl.bind(mainMod .. " + SHIFT + up",    hl.dsp.window.move({ direction = "up" }))
hl.bind(mainMod .. " + SHIFT + down",  hl.dsp.window.move({ direction = "down" }))
hl.bind(mainMod .. " + SHIFT + J", hl.dsp.window.move({ direction = "left" }))
hl.bind(mainMod .. " + SHIFT + semicolon", hl.dsp.window.move({ direction = "right" }))
hl.bind(mainMod .. " + SHIFT + L", hl.dsp.window.move({ direction = "up" }))
hl.bind(mainMod .. " + SHIFT + K", hl.dsp.window.move({ direction = "down" }))

-- Workspaces 1-9 (i3 has no workspace 10; SUPER+0 is the system menu).
for i = 1, 9 do
    hl.bind(mainMod .. " + " .. i,         hl.dsp.focus({ workspace = i }))
    hl.bind(mainMod .. " + SHIFT + " .. i, hl.dsp.window.move({ workspace = i }))
end

-- i3: Mod1+Tab next, Mod1+Shift+Tab prev, $mod+Tab back_and_forth,
-- Mod1+Ctrl+Left/Right prev/next.
hl.bind("ALT + Tab",       hl.dsp.focus({ workspace = "e+1" }))
hl.bind("ALT + SHIFT + Tab", hl.dsp.focus({ workspace = "e-1" }))
hl.bind("ALT + CONTROL + Right", hl.dsp.focus({ workspace = "e+1" }))
hl.bind("ALT + CONTROL + Left",  hl.dsp.focus({ workspace = "e-1" }))
hl.bind(mainMod .. " + Tab", hl.dsp.focus({ workspace = "previous" }))

-- Scroll through workspaces with SUPER + mouse wheel.
hl.bind(mainMod .. " + mouse_down", hl.dsp.focus({ workspace = "e+1" }))
hl.bind(mainMod .. " + mouse_up",   hl.dsp.focus({ workspace = "e-1" }))

-- Move/resize windows with SUPER + mouse drag.
hl.bind(mainMod .. " + mouse:272", hl.dsp.window.drag(),   { mouse = true })
hl.bind(mainMod .. " + mouse:273", hl.dsp.window.resize(), { mouse = true })

-- Scratchpad (i3: $mod+minus show, $mod+Shift+minus move).
hl.bind(mainMod .. " + minus",         hl.dsp.workspace.toggle_special("magic"))
hl.bind(mainMod .. " + SHIFT + minus", hl.dsp.window.move({ workspace = "special:magic" }))

-- Bar toggle (i3: $mod+b toggle, $mod+i invisible).
hl.bind(mainMod .. " + B", hl.dsp.exec_cmd("~/.config/hypr/scripts/waybar-toggle.sh"))
hl.bind(mainMod .. " + I", hl.dsp.exec_cmd("~/.config/hypr/scripts/waybar-toggle.sh"))

-- Exit / reload (i3: $mod+Shift+e nagbar, $mod+Shift+r restart, $mod+Shift+c reload).
hl.bind(mainMod .. " + L", hl.dsp.exec_cmd("~/.config/hypr/scripts/session.sh lock"))
hl.bind(mainMod .. " + SHIFT + E", hl.dsp.exec_cmd("~/.config/hypr/scripts/exit-prompt.sh"))
hl.bind(mainMod .. " + SHIFT + C", hl.dsp.reload_config())
hl.bind(mainMod .. " + SHIFT + R", hl.dsp.reload_config())

-- Volume (i3 used pactl with 10% steps; PipeWire/wpctl here).
hl.bind("XF86AudioRaiseVolume", hl.dsp.exec_cmd("wpctl set-volume -l 1.0 @DEFAULT_AUDIO_SINK@ 10%+"), { locked = true, repeating = true })
hl.bind("XF86AudioLowerVolume", hl.dsp.exec_cmd("wpctl set-volume @DEFAULT_AUDIO_SINK@ 10%-"),          { locked = true, repeating = true })
hl.bind("XF86AudioMute",        hl.dsp.exec_cmd("wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle"),           { locked = true })
hl.bind("XF86AudioMicMute",     hl.dsp.exec_cmd("wpctl set-mute @DEFAULT_AUDIO_SOURCE@ toggle"),         { locked = true })

-- Brightness (same as i3).
hl.bind("XF86MonBrightnessUp",   hl.dsp.exec_cmd("brightnessctl set 5%+"), { locked = true, repeating = true })
hl.bind("XF86MonBrightnessDown", hl.dsp.exec_cmd("brightnessctl set 5%-"), { locked = true, repeating = true })

-- Screenshots (i3 used maim + xclip; grim + slurp + wl-clipboard here).
hl.bind("Print", hl.dsp.exec_cmd([[grim -g "$(slurp)" - | wl-copy -t image/png]]))
hl.bind(mainMod .. " + Print", hl.dsp.exec_cmd([[
tmp=$(mktemp --suffix=.png); grim -g "$(slurp)" "$tmp" &&
cp "$tmp" "$HOME/Pictures/$(date +%s).png" &&
wl-copy -t image/png < "$tmp"; rm -f "$tmp"
]]))

-- Wallpaper tools.
hl.bind(mainMod .. " + SHIFT + W",         hl.dsp.exec_cmd("~/.config/i3/scripts/wallpaper-gui.py"))
hl.bind(mainMod .. " + SHIFT + ALT + W",   hl.dsp.exec_cmd("~/.config/i3/scripts/wallpaper.sh"))
hl.bind(mainMod .. " + SHIFT + N",         hl.dsp.exec_cmd("~/.config/i3/scripts/cycle-wallpaper.sh"))
hl.bind(mainMod .. " + SHIFT + T",         hl.dsp.exec_cmd("~/.config/i3/scripts/retheme.sh"))

----------------------------
---- SUBMAPS (i3 modes) ----
----------------------------

-- Resize mode: i3 $mod+r, vim keys move/grow by 10px, arrows by 1px.
hl.define_submap("resize", function()
    hl.bind("J", hl.dsp.window.resize({ x = -10, y = 0, relative = true }), { repeating = true })
    hl.bind("semicolon", hl.dsp.window.resize({ x = 10, y = 0, relative = true }), { repeating = true })
    hl.bind("K", hl.dsp.window.resize({ x = 0, y = 10, relative = true }), { repeating = true })
    hl.bind("L", hl.dsp.window.resize({ x = 0, y = -10, relative = true }), { repeating = true })

    hl.bind("left",  hl.dsp.window.resize({ x = -1, y = 0, relative = true }), { repeating = true })
    hl.bind("right", hl.dsp.window.resize({ x = 1, y = 0, relative = true }), { repeating = true })
    hl.bind("down",  hl.dsp.window.resize({ x = 0, y = 1, relative = true }), { repeating = true })
    hl.bind("up",    hl.dsp.window.resize({ x = 0, y = -1, relative = true }), { repeating = true })

    hl.bind("Return", hl.dsp.submap("reset"))
    hl.bind("Escape", hl.dsp.submap("reset"))
end)
hl.bind(mainMod .. " + R", hl.dsp.submap("resize"))

-- System menu: i3 $mod+0 mode "$mode_system".
hl.define_submap("system", function()
    hl.bind("K", hl.dsp.exec_cmd("~/.config/hypr/scripts/session.sh lock"))
    hl.bind("L", hl.dsp.exec_cmd("~/.config/hypr/scripts/session.sh logout"))
    hl.bind("U", hl.dsp.exec_cmd("~/.config/hypr/scripts/session.sh suspend"))
    hl.bind("H", hl.dsp.exec_cmd("~/.config/hypr/scripts/session.sh hibernate"))
    hl.bind("R", hl.dsp.exec_cmd("~/.config/hypr/scripts/session.sh reboot"))
    hl.bind("S", hl.dsp.exec_cmd("~/.config/hypr/scripts/session.sh shutdown"))

    hl.bind("Return", hl.dsp.submap("reset"))
    hl.bind("Escape", hl.dsp.submap("reset"))
end)
hl.bind(mainMod .. " + 0", hl.dsp.submap("system"))

-- Gaps mode: i3 $mod+Shift+g, (o) outer / (i) inner, +/-/0.
-- Hyprland gaps are global, so i3's "current vs all" distinction is gone.
local gaps = { inner = 14, outer = 4 }

local function set_gap(kind, value)
    value = math.max(0, value)
    gaps[kind] = value
    if kind == "inner" then
        hl.config({ general = { gaps_in = value } })
    else
        hl.config({ general = { gaps_out = value } })
    end
end

hl.define_submap("gaps", function()
    hl.bind("I", hl.dsp.submap("gaps_inner"))
    hl.bind("O", hl.dsp.submap("gaps_outer"))
    hl.bind("Return", hl.dsp.submap("reset"))
    hl.bind("Escape", hl.dsp.submap("reset"))
end)

hl.define_submap("gaps_inner", function()
    hl.bind("plus",  function() set_gap("inner", gaps.inner + 5) end)
    hl.bind("minus", function() set_gap("inner", gaps.inner - 5) end)
    hl.bind("0",     function() set_gap("inner", 0) end)
    hl.bind("SHIFT + plus",  function() set_gap("inner", gaps.inner + 5) end)
    hl.bind("SHIFT + minus", function() set_gap("inner", gaps.inner - 5) end)
    hl.bind("SHIFT + 0",     function() set_gap("inner", 0) end)
    hl.bind("Return", hl.dsp.submap("reset"))
    hl.bind("Escape", hl.dsp.submap("reset"))
end)

hl.define_submap("gaps_outer", function()
    hl.bind("plus",  function() set_gap("outer", gaps.outer + 5) end)
    hl.bind("minus", function() set_gap("outer", gaps.outer - 5) end)
    hl.bind("0",     function() set_gap("outer", 0) end)
    hl.bind("SHIFT + plus",  function() set_gap("outer", gaps.outer + 5) end)
    hl.bind("SHIFT + minus", function() set_gap("outer", gaps.outer - 5) end)
    hl.bind("SHIFT + 0",     function() set_gap("outer", 0) end)
    hl.bind("Return", hl.dsp.submap("reset"))
    hl.bind("Escape", hl.dsp.submap("reset"))
end)

hl.bind(mainMod .. " + SHIFT + G", hl.dsp.submap("gaps"))

--------------------------------
---- WINDOWS AND WORKSPACES ----
--------------------------------

-- 1px window borders in i3; 2px here so they stay visible at 1080p.
-- Ignore maximize requests so apps cannot open covering the whole workspace
-- instead of tiling (from Hyprland's example config).
hl.window_rule({
    name  = "suppress-maximize-events",
    match = { class = ".*" },
    suppress_event = "maximize",
})

-- end-4 style: no shadow on tiled windows, subtle shadow only on floats.
hl.window_rule({
    name  = "no-shadow-tiled",
    match = { float = 0 },
    no_shadow = true,
})

-- end-4 style: common dialogs/utilities open floating and centered.
hl.window_rule({
    name  = "file-dialogs",
    match = { title = "^(Open File|Select a File|Save As|File Upload|Choose wallpaper)(.*)$" },
    float = true,
    center = true,
})
hl.window_rule({
    name  = "file-dialog-wants",
    match = { title = "^(.*wants to (save|open))$" },
    float = true,
    center = true,
})
hl.window_rule({
    name  = "pavucontrol",
    match = { class = "^(pavucontrol|org\\.pulseaudio\\.pavucontrol)$" },
    float = true,
    center = true,
    size = { "(monitor_w*0.45)", "(monitor_h*0.45)" },
})
hl.window_rule({
    name  = "nm-connection-editor",
    match = { class = "^(nm-connection-editor)$" },
    float = true,
    center = true,
    size = { "(monitor_w*0.45)", "(monitor_h*0.45)" },
})

-- i3 wallpaper chooser: floating, 1040x720, centered.
hl.window_rule({
    name  = "wallpaper-gui",
    match = { class = "^(org\\.dwn\\.Wallpaper|wallpaper-gui)$" },
    float = true,
    center = true,
    size  = "1040 720",
})

-- XWayland rofi needs to float and be centered.
hl.window_rule({
    name  = "rofi",
    match = { class = "^(rofi|Rofi)$" },
    float = true,
    center = true,
})

-- GNOME Files: always floating, centered, sane default size.
hl.window_rule({
    name  = "nautilus-float",
    match = { class = "^(org\\.gnome\\.Nautilus|nautilus)$" },
    float = true,
    center = true,
    size  = "(monitor_w*0.55) (monitor_h*0.65)",
})

-- Spotify runs in CEF and repaints its whole surface on scroll/track change.
-- On the Intel iGPU, the global 0.9 opacity + blur + dim meant compositing a
-- ~1900x1016 translucent surface every frame. Keep it cheap: opaque, no blur,
-- no shadow, and no dimming when unfocused.
hl.window_rule({
    name    = "spotify-perf",
    match   = { class = "^(spotify|com\\.spotify\\.Client)$" },
    opacity = "1.0 override 1.0 override",
    no_blur = true,
    no_shadow = true,
    no_dim  = true,
})

hl.layer_rule({
    name  = "waybar-blur",
    match = { namespace = "waybar" },
    blur  = true,
})
hl.layer_rule({
    name  = "waybar-blur-alpha",
    match = { namespace = "waybar" },
    ignore_alpha = 0.6,
})
hl.window_rule({
    name  = "fix-xwayland-drags",
    match = {
        class      = "^$",
        title      = "^$",
        xwayland   = true,
        float      = true,
        fullscreen = false,
        pin        = false,
    },
    no_focus = true,
    no_blur  = true,
})
