"""GTK4 + Libadwaita configurator window and fullscreen screensaver window."""

from __future__ import annotations

import json
from pathlib import Path
import threading
import time

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Gdk", "4.0")
gi.require_version("WebKit", "6.0")

from gi.repository import Adw, Gdk, Gio, GLib, GObject, Gtk, WebKit

from .config import ClackConfig, REFRESH_MODES
from .exporter import (
    RESOLUTIONS,
    VIDEO_FORMATS,
    VIDEO_FPS_OPTIONS,
    export_board_image,
    export_board_video,
)
from .platform import detect_platform
from .presets import HEADER_ICON_OPTIONS, PRESET_ORDER, get_preset, list_presets

RENDERER_HTML = Path(__file__).resolve().parent / "renderer" / "index.html"

ACTION_BUTTON_CSS = b"""
button.clack-action-btn {
  transition: background-color 140ms ease, color 140ms ease, border-color 140ms ease;
}
button.clack-action-btn:hover:not(:disabled) {
  background-color: #f59e0b;
  color: #111214;
  border-color: #d97706;
}
button.clack-action-btn:hover:not(:disabled) image {
  color: #111214;
}
button.clack-action-btn:active:not(:disabled) {
  background-color: #d97706;
  color: #0b0c0e;
}
"""


def _hex_to_rgba(hex_color: str) -> Gdk.RGBA:
    rgba = Gdk.RGBA()
    if not rgba.parse(hex_color or "#000000"):
        rgba.parse("#000000")
    return rgba


def _rgba_to_hex(rgba: Gdk.RGBA) -> str:
    r = max(0, min(255, int(round(rgba.red * 255))))
    g = max(0, min(255, int(round(rgba.green * 255))))
    b = max(0, min(255, int(round(rgba.blue * 255))))
    return f"#{r:02x}{g:02x}{b:02x}"


def _create_webview() -> WebKit.WebView:
    webview = WebKit.WebView()
    webview.set_hexpand(True)
    webview.set_vexpand(True)
    settings = webview.get_settings()
    settings.set_enable_javascript(True)
    settings.set_enable_webgl(True)
    settings.set_allow_file_access_from_file_urls(True)
    settings.set_allow_universal_access_from_file_urls(False)
    settings.set_enable_developer_extras(False)
    bg = Gdk.RGBA()
    bg.parse("#0b0c0e")
    webview.set_background_color(bg)
    return webview


def _push_state_to_webview(
    webview: WebKit.WebView,
    config: ClackConfig,
    animate: bool = True,
) -> None:
    cfg_json = json.dumps(config.to_renderer_config(for_export=False))
    content_json = json.dumps(config.content)
    anim_js = "true" if animate else "false"
    script = (
        f"if (window.ClackEngine) {{"
        f"  window.ClackEngine.setConfig({cfg_json});"
        f"  window.ClackEngine.setContent({content_json}, {{animate: {anim_js}}});"
        f"}}"
    )
    webview.evaluate_javascript(script, -1, None, None, None, None, None)


class ScreensaverWindow(Adw.ApplicationWindow):
    """Frameless fullscreen cursor-hidden board that exits on input."""

    def __init__(self, app: Adw.Application, config: ClackConfig) -> None:
        super().__init__(application=app, title="Clack Screensaver")
        self._config = config
        self._armed_at = time.monotonic() + 0.65
        self._pointer_origin: tuple[float, float] | None = None
        self._closing = False
        self._refresh_timer_id: int | None = None

        self.set_decorated(False)
        self.set_cursor_from_name("none")

        self._webview = _create_webview()
        self._webview.set_cursor_from_name("none")
        self._webview.connect("load-changed", self._on_load_changed)
        self.set_content(self._webview)

        self.connect("close-request", self._on_close_request)

        key_ctrl = Gtk.EventControllerKey()
        key_ctrl.connect("key-pressed", self._on_key_pressed)
        self.add_controller(key_ctrl)

        click_ctrl = Gtk.GestureClick()
        click_ctrl.set_button(0)
        click_ctrl.connect("pressed", self._on_pointer_event)
        self.add_controller(click_ctrl)

        motion_ctrl = Gtk.EventControllerMotion()
        motion_ctrl.connect("motion", self._on_motion)
        self.add_controller(motion_ctrl)

        self._webview.load_uri(RENDERER_HTML.as_uri())
        self.fullscreen()

    def _start_refresh_timer(self) -> None:
        self._stop_refresh_timer()
        interval_ms = self._config.get_refresh_interval_ms()
        if interval_ms is not None:
            self._refresh_timer_id = GLib.timeout_add(interval_ms, self._on_refresh_tick)

    def _stop_refresh_timer(self) -> None:
        if self._refresh_timer_id is not None:
            GLib.source_remove(self._refresh_timer_id)
            self._refresh_timer_id = None

    def _on_refresh_tick(self) -> bool:
        if self._closing:
            self._refresh_timer_id = None
            return GLib.SOURCE_REMOVE
        self._webview.evaluate_javascript(
            "window.ClackEngine && window.ClackEngine.triggerFlip();",
            -1,
            None,
            None,
            None,
            None,
            None,
        )
        return GLib.SOURCE_CONTINUE

    def _on_load_changed(self, _view: WebKit.WebView, event: WebKit.LoadEvent) -> None:
        if event != WebKit.LoadEvent.FINISHED:
            return
        self._webview.evaluate_javascript(
            "document.body.classList.add('screensaver');",
            -1,
            None,
            None,
            None,
            None,
            None,
        )
        _push_state_to_webview(self._webview, self._config, animate=False)
        GLib.timeout_add(
            220,
            lambda: (
                self._webview.evaluate_javascript(
                    "window.ClackEngine && window.ClackEngine.triggerFlip();",
                    -1,
                    None,
                    None,
                    None,
                    None,
                    None,
                ),
                GLib.SOURCE_REMOVE,
            )[1],
        )
        self._start_refresh_timer()

    def _on_close_request(self, *_args) -> bool:
        self._closing = True
        self._stop_refresh_timer()
        return False

    def _dismiss(self) -> None:
        if self._closing:
            return
        if time.monotonic() < self._armed_at:
            return
        self._closing = True
        self._stop_refresh_timer()
        self.close()

    def _on_key_pressed(self, *_args) -> bool:
        self._dismiss()
        return True

    def _on_pointer_event(self, *_args) -> None:
        self._dismiss()

    def _on_motion(self, _ctrl: Gtk.EventControllerMotion, x: float, y: float) -> None:
        if time.monotonic() < self._armed_at:
            self._pointer_origin = (x, y)
            return
        if self._pointer_origin is None:
            self._pointer_origin = (x, y)
            return
        dx = abs(x - self._pointer_origin[0])
        dy = abs(y - self._pointer_origin[1])
        if dx > 6 or dy > 6:
            self._dismiss()


class ClackWindow(Adw.ApplicationWindow):
    """Main Libadwaita configurator window with live preview and sidebar."""

    def __init__(self, app: Adw.Application, config: ClackConfig) -> None:
        super().__init__(application=app, title="Clack")
        self._app = app
        self.config = config
        self.platform = detect_platform()
        self._renderer_ready = False
        self._updating_ui = False
        self._save_timer_id: int | None = None
        self._content_timer_id: int | None = None
        self._refresh_timer_id: int | None = None
        self._export_busy = False
        self._export_cancel_event: threading.Event | None = None

        self.set_default_size(1280, 780)
        self.set_size_request(760, 520)

        self._install_css()
        self._build_ui()
        self._sync_controls_from_config()
        self.connect("notify::visible", self._on_visibility_changed)
        self.connect("close-request", self._on_close_request)
        self._webview.load_uri(RENDERER_HTML.as_uri())

    def _install_css(self) -> None:
        provider = Gtk.CssProvider()
        provider.load_from_data(ACTION_BUTTON_CSS)
        display = Gdk.Display.get_default()
        if display is not None:
            Gtk.StyleContext.add_provider_for_display(
                display,
                provider,
                Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
            )

    def _build_ui(self) -> None:
        self._toast_overlay = Adw.ToastOverlay()
        self.set_content(self._toast_overlay)

        self._split_view = Adw.OverlaySplitView()
        self._split_view.set_sidebar_position(Gtk.PackType.END)
        self._split_view.set_min_sidebar_width(320)
        self._split_view.set_max_sidebar_width(400)
        self._split_view.set_sidebar_width_fraction(0.31)
        self._split_view.set_show_sidebar(True)
        self._toast_overlay.set_child(self._split_view)

        bp = Adw.Breakpoint.new(
            Adw.BreakpointCondition.parse("max-width: 880sp")
        )
        bp.add_setter(self._split_view, "collapsed", True)
        self.add_breakpoint(bp)

        # Main preview area
        preview_toolbar = Adw.ToolbarView()
        header = Adw.HeaderBar()
        header.set_title_widget(Adw.WindowTitle(title="Clack", subtitle="Split-Flap Display"))

        flip_btn = Gtk.Button(label="Trigger Flip")
        flip_btn.set_icon_name("view-refresh-symbolic")
        flip_btn.set_tooltip_text("Re-animate all tiles on the board")
        flip_btn.add_css_class("clack-action-btn")
        flip_btn.connect("clicked", lambda *_: self.trigger_flip())
        header.pack_start(flip_btn)

        sidebar_toggle = Gtk.ToggleButton()
        sidebar_toggle.set_icon_name("sidebar-show-right-symbolic")
        sidebar_toggle.set_tooltip_text("Toggle controls panel")
        sidebar_toggle.set_active(True)
        self._split_view.bind_property(
            "show-sidebar",
            sidebar_toggle,
            "active",
            GObject.BindingFlags.BIDIRECTIONAL | GObject.BindingFlags.SYNC_CREATE,
        )
        header.pack_end(sidebar_toggle)

        preview_toolbar.add_top_bar(header)

        self._webview = _create_webview()
        self._webview.connect("load-changed", self._on_webview_load_changed)
        preview_toolbar.set_content(self._webview)
        self._split_view.set_content(preview_toolbar)

        # Sidebar controls
        sidebar_toolbar = Adw.ToolbarView()
        sidebar_header = Adw.HeaderBar()
        sidebar_header.set_show_title(True)
        sidebar_header.set_title_widget(Adw.WindowTitle(title="Controls"))
        sidebar_toolbar.add_top_bar(sidebar_header)

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scrolled.set_vexpand(True)

        self._sidebar_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        self._sidebar_box.set_margin_top(12)
        self._sidebar_box.set_margin_bottom(18)
        self._sidebar_box.set_margin_start(14)
        self._sidebar_box.set_margin_end(14)

        self._build_preset_group()
        self._build_content_group()
        self._build_grid_group()
        self._build_motion_group()
        self._build_color_group()
        self._build_actions_group()

        scrolled.set_child(self._sidebar_box)
        sidebar_toolbar.set_content(scrolled)
        self._split_view.set_sidebar(sidebar_toolbar)

    def _build_preset_group(self) -> None:
        group = Adw.PreferencesGroup(title="Preset")
        presets = list_presets()
        labels = Gtk.StringList.new([p.label for p in presets])
        self._preset_row = Adw.ComboRow(title="Display Style", model=labels)
        self._preset_row.set_subtitle("Your edits are saved per preset.")
        self._preset_row.connect("notify::selected", self._on_preset_changed)
        group.add(self._preset_row)

        self._title_row = Adw.EntryRow(title="Header Title")
        self._title_row.connect("changed", self._on_title_changed)
        group.add(self._title_row)

        icon_labels = Gtk.StringList.new([label for _id, label in HEADER_ICON_OPTIONS])
        self._header_icon_row = Adw.ComboRow(title="Header Icon", model=icon_labels)
        self._header_icon_row.connect("notify::selected", self._on_header_icon_changed)
        group.add(self._header_icon_row)

        self._sidebar_box.append(group)

    def _build_content_group(self) -> None:
        self._content_group = Adw.PreferencesGroup(title="Content")

        reset_btn = Gtk.Button(label="Reset to Default")
        reset_btn.set_icon_name("edit-undo-symbolic")
        reset_btn.add_css_class("flat")
        reset_btn.set_tooltip_text("Restore sample content for the active preset only")
        reset_btn.connect("clicked", self._on_reset_preset_clicked)
        self._content_group.set_header_suffix(reset_btn)

        # Collapsible dynamic token reference so editor stays compact
        token_expander = Gtk.Expander(label="Dynamic Tokens")
        token_expander.set_expanded(False)
        token_expander.set_margin_bottom(6)
        token_label = Gtk.Label(
            label="{HH:MM}  {HH:MM:SS}  {TIME}  {DATE}  {DAY}  {MONTH}  {YEAR}",
            xalign=0.0,
            wrap=True,
        )
        token_label.add_css_class("dim-label")
        token_label.add_css_class("caption")
        token_label.set_margin_top(4)
        token_label.set_margin_start(6)
        token_label.set_selectable(True)
        token_expander.set_child(token_label)
        self._content_group.add(token_expander)

        # Truncation warning indicator
        self._truncation_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self._truncation_box.set_margin_bottom(6)
        self._truncation_box.set_visible(False)
        warn_icon = Gtk.Image.new_from_icon_name("dialog-warning-symbolic")
        warn_icon.add_css_class("warning")
        self._truncation_label = Gtk.Label(xalign=0.0, wrap=True)
        self._truncation_label.add_css_class("caption")
        self._truncation_label.add_css_class("warning")
        self._truncation_box.append(warn_icon)
        self._truncation_box.append(self._truncation_label)
        self._content_group.add(self._truncation_box)

        # Minimal mode: multiline text editor
        self._minimal_editor_frame = Gtk.Frame()
        self._minimal_editor_frame.set_margin_top(4)
        self._text_view = Gtk.TextView()
        self._text_view.set_monospace(True)
        self._text_view.set_top_margin(8)
        self._text_view.set_bottom_margin(8)
        self._text_view.set_left_margin(10)
        self._text_view.set_right_margin(10)
        self._text_view.set_size_request(-1, 110)
        self._text_view.get_buffer().connect("changed", self._on_minimal_text_changed)
        self._minimal_editor_frame.set_child(self._text_view)
        self._content_group.add(self._minimal_editor_frame)

        # Structured mode (status / airport): dynamic row editor container
        self._structured_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self._structured_box.set_margin_top(4)
        self._rows_list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self._structured_box.append(self._rows_list_box)

        add_row_btn = Gtk.Button(label="Add Row")
        add_row_btn.set_icon_name("list-add-symbolic")
        add_row_btn.connect("clicked", self._on_add_structured_row)
        self._structured_box.append(add_row_btn)

        self._content_group.add(self._structured_box)
        self._sidebar_box.append(self._content_group)

    def _build_grid_group(self) -> None:
        group = Adw.PreferencesGroup(title="Grid Size")

        self._rows_spin = Adw.SpinRow.new_with_range(1, 16, 1)
        self._rows_spin.set_title("Rows")
        self._rows_spin.connect("notify::value", self._on_grid_changed)
        group.add(self._rows_spin)

        self._cols_spin = Adw.SpinRow.new_with_range(6, 48, 1)
        self._cols_spin.set_title("Columns")
        self._cols_spin.connect("notify::value", self._on_grid_changed)
        group.add(self._cols_spin)

        self._sidebar_box.append(group)

    def _build_motion_group(self) -> None:
        group = Adw.PreferencesGroup(title="Motion &amp; Refresh")

        speed_row = Adw.ActionRow(title="Flip Speed", subtitle="ms per drum step")
        self._speed_scale = Gtk.Scale.new_with_range(
            Gtk.Orientation.HORIZONTAL, 15, 200, 5
        )
        self._speed_scale.set_draw_value(True)
        self._speed_scale.set_value_pos(Gtk.PositionType.RIGHT)
        self._speed_scale.set_size_request(140, -1)
        self._speed_scale.set_valign(Gtk.Align.CENTER)
        self._speed_scale.connect("value-changed", self._on_motion_changed)
        speed_row.add_suffix(self._speed_scale)
        group.add(speed_row)

        stagger_row = Adw.ActionRow(title="Stagger Delay", subtitle="ms between tiles")
        self._stagger_scale = Gtk.Scale.new_with_range(
            Gtk.Orientation.HORIZONTAL, 0, 120, 2
        )
        self._stagger_scale.set_draw_value(True)
        self._stagger_scale.set_value_pos(Gtk.PositionType.RIGHT)
        self._stagger_scale.set_size_request(140, -1)
        self._stagger_scale.set_valign(Gtk.Align.CENTER)
        self._stagger_scale.connect("value-changed", self._on_motion_changed)
        stagger_row.add_suffix(self._stagger_scale)
        group.add(stagger_row)

        # Refresh / repeat cadence
        self._refresh_mode_row = Adw.ComboRow(
            title="Auto Refresh",
            model=Gtk.StringList.new(["Manual", "Interval (sec)", "Repeats / Min"]),
        )
        self._refresh_mode_row.connect("notify::selected", self._on_refresh_changed)
        group.add(self._refresh_mode_row)

        self._interval_spin = Adw.SpinRow.new_with_range(1, 3600, 1)
        self._interval_spin.set_title("Interval (seconds)")
        self._interval_spin.connect("notify::value", self._on_refresh_changed)
        group.add(self._interval_spin)

        self._rpm_spin = Adw.SpinRow.new_with_range(0.1, 30.0, 0.5)
        self._rpm_spin.set_digits(1)
        self._rpm_spin.set_title("Repeats per Minute")
        self._rpm_spin.set_subtitle("e.g. 0.5, 1, 2, 4, or custom")
        self._rpm_spin.connect("notify::value", self._on_refresh_changed)
        group.add(self._rpm_spin)

        self._sidebar_box.append(group)

    def _build_color_group(self) -> None:
        group = Adw.PreferencesGroup(title="Colors")

        def make_color_row(title: str, attr: str) -> Gtk.ColorDialogButton:
            row = Adw.ActionRow(title=title)
            dialog = Gtk.ColorDialog()
            dialog.set_with_alpha(False)
            btn = Gtk.ColorDialogButton(dialog=dialog)
            btn.set_valign(Gtk.Align.CENTER)
            btn.connect("notify::rgba", self._on_color_changed, attr)
            row.add_suffix(btn)
            group.add(row)
            return btn

        self._color_buttons = {
            "background_color": make_color_row("Background", "background_color"),
            "tile_color": make_color_row("Tile Color", "tile_color"),
            "text_color": make_color_row("Text Color", "text_color"),
            "accent_color": make_color_row("Accent / Header", "accent_color"),
            "header_title_color": make_color_row("Header Title", "header_title_color"),
            "header_icon_color": make_color_row("Header Icon", "header_icon_color"),
            "status_ok_color": make_color_row("Status: OK", "status_ok_color"),
            "status_warn_color": make_color_row("Status: Warn", "status_warn_color"),
            "status_alert_color": make_color_row("Status: Alert", "status_alert_color"),
        }

        self._sidebar_box.append(group)

    def _build_actions_group(self) -> None:
        group = Adw.PreferencesGroup(title="Export &amp; Display")

        res_keys = list(RESOLUTIONS.keys())
        self._res_row = Adw.ComboRow(
            title="Resolution",
            model=Gtk.StringList.new(res_keys),
        )
        self._res_row.connect("notify::selected", self._on_export_setting_changed)
        group.add(self._res_row)

        self._fill_frame_row = Adw.SwitchRow(
            title="Fill Frame",
            subtitle="Tight margin so board fills 1080p/1440p/4K frame",
        )
        self._fill_frame_row.connect("notify::active", self._on_export_setting_changed)
        group.add(self._fill_frame_row)

        self._margin_spin = Adw.SpinRow.new_with_range(0, 20, 1)
        self._margin_spin.set_title("Margin (%)")
        self._margin_spin.connect("notify::value", self._on_export_setting_changed)
        group.add(self._margin_spin)

        # Video export options
        self._video_fmt_row = Adw.ComboRow(
            title="Video Format",
            model=Gtk.StringList.new([f.upper() for f in VIDEO_FORMATS]),
        )
        self._video_fmt_row.connect("notify::selected", self._on_video_setting_changed)
        group.add(self._video_fmt_row)

        self._video_fps_row = Adw.ComboRow(
            title="Video FPS",
            model=Gtk.StringList.new([str(f) for f in VIDEO_FPS_OPTIONS]),
        )
        self._video_fps_row.connect("notify::selected", self._on_video_setting_changed)
        group.add(self._video_fps_row)

        self._video_dur_spin = Adw.SpinRow.new_with_range(1, 20, 1)
        self._video_dur_spin.set_title("Video Duration (s)")
        self._video_dur_spin.connect("notify::value", self._on_video_setting_changed)
        group.add(self._video_dur_spin)

        btn_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        btn_box.set_margin_top(10)

        # Single horizontal row of 3 icon action buttons
        icon_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        icon_row.set_homogeneous(True)

        flip_btn = Gtk.Button()
        flip_btn.set_icon_name("view-refresh-symbolic")
        flip_btn.set_tooltip_text("Trigger Flip")
        flip_btn.add_css_class("clack-action-btn")
        flip_btn.connect("clicked", lambda *_: self.trigger_flip())
        icon_row.append(flip_btn)

        screensaver_btn = Gtk.Button()
        screensaver_btn.set_icon_name("view-fullscreen-symbolic")
        screensaver_btn.set_tooltip_text("Launch Screensaver")
        screensaver_btn.add_css_class("clack-action-btn")
        screensaver_btn.connect("clicked", self._on_screensaver_clicked)
        icon_row.append(screensaver_btn)

        wallpaper_btn = Gtk.Button()
        wallpaper_btn.set_icon_name("preferences-desktop-wallpaper-symbolic")
        wallpaper_btn.set_sensitive(self.platform.supports_layer_shell)
        wallpaper_btn.set_tooltip_text(self.platform.live_wallpaper_reason)
        wallpaper_btn.add_css_class("clack-action-btn")
        wallpaper_btn.connect("clicked", self._on_wallpaper_clicked)
        icon_row.append(wallpaper_btn)

        btn_box.append(icon_row)

        self._export_img_btn = Gtk.Button(label="EXPORT IMAGE")
        self._export_img_btn.add_css_class("clack-action-btn")
        self._export_img_btn.set_tooltip_text("Export still image (PNG/JPG)")
        self._export_img_btn.connect("clicked", self._on_export_clicked)
        btn_box.append(self._export_img_btn)

        self._export_vid_btn = Gtk.Button(label="EXPORT VIDEO")
        self._export_vid_btn.add_css_class("clack-action-btn")
        self._export_vid_btn.set_sensitive(self.platform.has_ffmpeg)
        self._export_vid_btn.set_tooltip_text(
            "Export animated MP4 or WebM video"
            if self.platform.has_ffmpeg
            else self.platform.video_export_hint
        )
        self._export_vid_btn.connect("clicked", self._on_export_video_clicked)
        btn_box.append(self._export_vid_btn)

        # Live video export progress row with Cancel button
        self._export_progress_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self._export_progress_box.set_visible(False)
        self._export_progress_label = Gtk.Label(xalign=0.0, hexpand=True, wrap=True)
        self._export_progress_label.add_css_class("caption")
        self._export_cancel_btn = Gtk.Button(label="Cancel")
        self._export_cancel_btn.add_css_class("destructive-action")
        self._export_cancel_btn.connect("clicked", self._on_export_cancel_clicked)
        self._export_progress_box.append(self._export_progress_label)
        self._export_progress_box.append(self._export_cancel_btn)
        btn_box.append(self._export_progress_box)

        note = Gtk.Label(
            label=f"Session: {self.platform.desktop} ({self.platform.session_type})",
            xalign=0.0,
        )
        note.add_css_class("dim-label")
        note.add_css_class("caption")
        note.set_wrap(True)
        btn_box.append(note)

        group.add(btn_box)
        self._sidebar_box.append(group)

    def _sync_controls_from_config(self) -> None:
        self._updating_ui = True
        try:
            preset_idx = (
                PRESET_ORDER.index(self.config.preset)
                if self.config.preset in PRESET_ORDER
                else 0
            )
            self._preset_row.set_selected(preset_idx)
            self._title_row.set_text(self.config.title or "")
            self._title_row.set_visible(self.config.preset != "minimal")

            icon_keys = [k for k, _label in HEADER_ICON_OPTIONS]
            icon_idx = (
                icon_keys.index(self.config.header_icon)
                if self.config.header_icon in icon_keys
                else 0
            )
            self._header_icon_row.set_selected(icon_idx)
            self._header_icon_row.set_visible(self.config.preset != "minimal")

            self._rows_spin.set_value(self.config.rows)
            self._cols_spin.set_value(self.config.cols)
            self._speed_scale.set_value(self.config.flip_speed_ms)
            self._stagger_scale.set_value(self.config.stagger_ms)

            mode_idx = (
                REFRESH_MODES.index(self.config.refresh_mode)
                if self.config.refresh_mode in REFRESH_MODES
                else 0
            )
            self._refresh_mode_row.set_selected(mode_idx)
            self._interval_spin.set_value(self.config.refresh_interval_sec)
            self._interval_spin.set_visible(self.config.refresh_mode == "interval")
            self._rpm_spin.set_value(self.config.refresh_rpm)
            self._rpm_spin.set_visible(self.config.refresh_mode == "rpm")

            for attr, btn in self._color_buttons.items():
                btn.set_rgba(_hex_to_rgba(getattr(self.config, attr)))

            res_keys = list(RESOLUTIONS.keys())
            if self.config.export_resolution in res_keys:
                self._res_row.set_selected(res_keys.index(self.config.export_resolution))
            self._fill_frame_row.set_active(bool(self.config.export_fill_frame))
            self._margin_spin.set_value(int(self.config.export_margin_pct))
            self._margin_spin.set_sensitive(not self.config.export_fill_frame)

            if self.config.export_video_format in VIDEO_FORMATS:
                self._video_fmt_row.set_selected(
                    VIDEO_FORMATS.index(self.config.export_video_format)
                )
            if self.config.export_video_fps in VIDEO_FPS_OPTIONS:
                self._video_fps_row.set_selected(
                    VIDEO_FPS_OPTIONS.index(self.config.export_video_fps)
                )
            self._video_dur_spin.set_value(float(self.config.export_video_duration_sec))

            is_text_mode = self.config.preset in ("minimal", "calendar")
            self._minimal_editor_frame.set_visible(is_text_mode)
            self._structured_box.set_visible(not is_text_mode)

            if is_text_mode:
                lines = [
                    row if isinstance(row, str) else row.get("text", "")
                    for row in self.config.content
                ]
                self._text_view.get_buffer().set_text("\n".join(lines))
            else:
                self._rebuild_structured_rows()
        finally:
            self._updating_ui = False

    def _rebuild_structured_rows(self) -> None:
        child = self._rows_list_box.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            self._rows_list_box.remove(child)
            child = nxt

        preset = self.config.preset
        for idx, row_data in enumerate(self.config.content):
            data = row_data if isinstance(row_data, dict) else {}
            card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)

            if preset == "status":
                e_label = Gtk.Entry(placeholder_text="Label", hexpand=True)
                e_label.set_text(str(data.get("label", "")))
                e_label.connect("changed", self._on_structured_field_changed, idx, "label")

                e_meta = Gtk.Entry(placeholder_text="Time", width_chars=6)
                e_meta.set_text(str(data.get("meta", "")))
                e_meta.connect("changed", self._on_structured_field_changed, idx, "meta")

                e_status = Gtk.Entry(placeholder_text="Status", width_chars=8)
                e_status.set_text(str(data.get("status", "")))
                e_status.connect("changed", self._on_structured_field_changed, idx, "status")

                state_dd = Gtk.DropDown.new_from_strings(["ok", "warn", "alert"])
                cur_state = data.get("state", "ok")
                state_dd.set_selected(
                    ["ok", "warn", "alert"].index(cur_state)
                    if cur_state in ("ok", "warn", "alert")
                    else 0
                )
                state_dd.connect("notify::selected", self._on_structured_state_changed, idx)

                card.append(e_label)
                card.append(e_meta)
                card.append(e_status)
                card.append(state_dd)
            else:
                e_col1 = Gtk.Entry(placeholder_text="Destination", hexpand=True)
                e_col1.set_text(str(data.get("col1", "")))
                e_col1.connect("changed", self._on_structured_field_changed, idx, "col1")

                e_col2 = Gtk.Entry(placeholder_text="Time", width_chars=6)
                e_col2.set_text(str(data.get("col2", "")))
                e_col2.connect("changed", self._on_structured_field_changed, idx, "col2")

                e_col3 = Gtk.Entry(placeholder_text="Gate", width_chars=6)
                e_col3.set_text(str(data.get("col3", "")))
                e_col3.connect("changed", self._on_structured_field_changed, idx, "col3")

                card.append(e_col1)
                card.append(e_col2)
                card.append(e_col3)

            rm_btn = Gtk.Button()
            rm_btn.set_icon_name("user-trash-symbolic")
            rm_btn.add_css_class("flat")
            rm_btn.set_tooltip_text("Remove row")
            rm_btn.connect("clicked", self._on_remove_structured_row, idx)
            card.append(rm_btn)

            self._rows_list_box.append(card)

    def _schedule_save(self) -> None:
        if self._save_timer_id is not None:
            GLib.source_remove(self._save_timer_id)
        self._save_timer_id = GLib.timeout_add(350, self._flush_save)

    def _flush_save(self) -> bool:
        self._save_timer_id = None
        try:
            self.config.save()
        except OSError:
            pass
        return GLib.SOURCE_REMOVE

    def _push_update(self, animate: bool = False) -> None:
        self.config.save_current_content()
        if self._renderer_ready:
            _push_state_to_webview(self._webview, self.config, animate=animate)
            self._check_truncation()
        self._schedule_save()

    def _check_truncation(self) -> None:
        if not self._renderer_ready:
            return

        def on_result(view, result):
            try:
                val = view.evaluate_javascript_finish(result)
                raw = val.to_string() if val is not None else "[]"
                items = json.loads(raw) if raw else []
            except Exception:
                items = []

            if items:
                first = items[0]
                more = f" (+{len(items) - 1} more)" if len(items) > 1 else ""
                self._truncation_label.set_text(
                    f"Row {first['row']} '{first['field']}' exceeds {first['maxWidth']} tiles: "
                    f"{first['text']}{more}"
                )
                self._truncation_box.set_visible(True)
            else:
                self._truncation_box.set_visible(False)

        self._webview.evaluate_javascript(
            "JSON.stringify(window.ClackEngine ? window.ClackEngine.getTruncatedItems() : []);",
            -1,
            None,
            None,
            None,
            on_result,
        )

    def _schedule_content_push(self) -> None:
        if self._content_timer_id is not None:
            GLib.source_remove(self._content_timer_id)
        self._content_timer_id = GLib.timeout_add(
            180,
            lambda: (
                setattr(self, "_content_timer_id", None),
                self._push_update(animate=True),
                GLib.SOURCE_REMOVE,
            )[2],
        )

    def _restart_refresh_timer(self) -> None:
        self._stop_refresh_timer()
        if not self.get_visible():
            return
        interval_ms = self.config.get_refresh_interval_ms()
        if interval_ms is not None:
            self._refresh_timer_id = GLib.timeout_add(interval_ms, self._on_refresh_tick)

    def _stop_refresh_timer(self) -> None:
        if self._refresh_timer_id is not None:
            GLib.source_remove(self._refresh_timer_id)
            self._refresh_timer_id = None

    def _on_refresh_tick(self) -> bool:
        if not self.get_visible():
            self._refresh_timer_id = None
            return GLib.SOURCE_REMOVE
        self.trigger_flip()
        return GLib.SOURCE_CONTINUE

    def _on_visibility_changed(self, *_args) -> None:
        if self.get_visible():
            self._restart_refresh_timer()
        else:
            self._stop_refresh_timer()

    def _on_close_request(self, *_args) -> bool:
        self._stop_refresh_timer()
        self.config.save_current_content()
        try:
            self.config.save()
        except OSError:
            pass
        return False

    def _show_toast(self, message: str) -> None:
        toast = Adw.Toast.new(message)
        toast.set_timeout(4)
        self._toast_overlay.add_toast(toast)

    # --- Event handlers ---

    def _on_webview_load_changed(
        self, _view: WebKit.WebView, event: WebKit.LoadEvent
    ) -> None:
        if event != WebKit.LoadEvent.FINISHED:
            return
        self._renderer_ready = True
        _push_state_to_webview(self._webview, self.config, animate=False)
        self._check_truncation()
        self._restart_refresh_timer()

    def _on_preset_changed(self, row: Adw.ComboRow, _param) -> None:
        if self._updating_ui:
            return
        idx = row.get_selected()
        if 0 <= idx < len(PRESET_ORDER):
            preset_id = PRESET_ORDER[idx]
            self.config.apply_preset(
                preset_id, reset_content=False, preserve_user_content=True
            )
            self._sync_controls_from_config()
            self._push_update(animate=False)
            self.trigger_flip()

    def _on_reset_preset_clicked(self, _btn: Gtk.Button) -> None:
        preset = get_preset(self.config.preset)
        dialog = Adw.AlertDialog.new(
            f"Reset {preset.label}?",
            "This restores only the active preset's default sample content. Other presets keep your edits.",
        )
        dialog.add_response("cancel", "Cancel")
        dialog.add_response("reset", "Reset to Default")
        dialog.set_response_appearance("reset", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.set_default_response("cancel")
        dialog.connect("response", self._on_reset_preset_response)
        dialog.present(self)

    def _on_reset_preset_response(self, _dialog: Adw.AlertDialog, response: str) -> None:
        if response != "reset":
            return
        self.config.reset_preset_content()
        self._sync_controls_from_config()
        self._push_update(animate=False)
        self.trigger_flip()
        self._show_toast(f"Restored default content for {get_preset(self.config.preset).label}.")

    def _on_title_changed(self, row: Adw.EntryRow) -> None:
        if self._updating_ui:
            return
        self.config.title = row.get_text()
        self._push_update(animate=False)

    def _on_header_icon_changed(self, row: Adw.ComboRow, _param) -> None:
        if self._updating_ui:
            return
        icon_keys = [k for k, _label in HEADER_ICON_OPTIONS]
        idx = row.get_selected()
        if 0 <= idx < len(icon_keys):
            self.config.header_icon = icon_keys[idx]
            self._push_update(animate=False)

    def _on_minimal_text_changed(self, buffer: Gtk.TextBuffer) -> None:
        if self._updating_ui:
            return
        start, end = buffer.get_bounds()
        text = buffer.get_text(start, end, False)
        self.config.content = text.splitlines() or [""]
        self._schedule_content_push()

    def _on_structured_field_changed(
        self, entry: Gtk.Entry, idx: int, field: str
    ) -> None:
        if self._updating_ui or idx >= len(self.config.content):
            return
        row = self.config.content[idx]
        if not isinstance(row, dict):
            row = {}
            self.config.content[idx] = row
        row[field] = entry.get_text()
        self._schedule_content_push()

    def _on_structured_state_changed(
        self, dropdown: Gtk.DropDown, _param, idx: int
    ) -> None:
        if self._updating_ui or idx >= len(self.config.content):
            return
        states = ("ok", "warn", "alert")
        sel = dropdown.get_selected()
        if 0 <= sel < len(states):
            row = self.config.content[idx]
            if not isinstance(row, dict):
                row = {}
                self.config.content[idx] = row
            row["state"] = states[sel]
            self._push_update(animate=False)

    def _on_add_structured_row(self, _btn: Gtk.Button) -> None:
        if self.config.preset == "status":
            self.config.content.append(
                {"label": "NEW ITEM", "meta": "{HH:MM}", "status": "ON TIME", "state": "ok"}
            )
        else:
            self.config.content.append({"col1": "CITY", "col2": "{HH:MM}", "col3": "A 01"})
        self.config.rows = max(self.config.rows, len(self.config.content))
        self._sync_controls_from_config()
        self._push_update(animate=False)

    def _on_remove_structured_row(self, _btn: Gtk.Button, idx: int) -> None:
        if 0 <= idx < len(self.config.content):
            self.config.content.pop(idx)
            self._sync_controls_from_config()
            self._push_update(animate=False)

    def _on_grid_changed(self, _row: Adw.SpinRow, _param) -> None:
        if self._updating_ui:
            return
        self.config.rows = int(self._rows_spin.get_value())
        self.config.cols = int(self._cols_spin.get_value())
        self._push_update(animate=False)

    def _on_motion_changed(self, _scale: Gtk.Scale) -> None:
        if self._updating_ui:
            return
        self.config.flip_speed_ms = int(self._speed_scale.get_value())
        self.config.stagger_ms = int(self._stagger_scale.get_value())
        self._push_update(animate=False)

    def _on_refresh_changed(self, *_args) -> None:
        if self._updating_ui:
            return
        mode_idx = self._refresh_mode_row.get_selected()
        if 0 <= mode_idx < len(REFRESH_MODES):
            self.config.refresh_mode = REFRESH_MODES[mode_idx]
        self.config.refresh_interval_sec = float(self._interval_spin.get_value())
        self.config.refresh_rpm = float(self._rpm_spin.get_value())
        self._interval_spin.set_visible(self.config.refresh_mode == "interval")
        self._rpm_spin.set_visible(self.config.refresh_mode == "rpm")
        self._restart_refresh_timer()
        self._schedule_save()

    def _on_color_changed(
        self, btn: Gtk.ColorDialogButton, _param, attr: str
    ) -> None:
        if self._updating_ui:
            return
        setattr(self.config, attr, _rgba_to_hex(btn.get_rgba()))
        self._push_update(animate=False)

    def _on_export_setting_changed(self, *_args) -> None:
        if self._updating_ui:
            return
        res_keys = list(RESOLUTIONS.keys())
        idx = self._res_row.get_selected()
        if 0 <= idx < len(res_keys):
            self.config.export_resolution = res_keys[idx]
        self.config.export_fill_frame = bool(self._fill_frame_row.get_active())
        self.config.export_margin_pct = int(self._margin_spin.get_value())
        self._margin_spin.set_sensitive(not self.config.export_fill_frame)
        self._push_update(animate=False)

    def _on_video_setting_changed(self, *_args) -> None:
        if self._updating_ui:
            return
        fmt_idx = self._video_fmt_row.get_selected()
        if 0 <= fmt_idx < len(VIDEO_FORMATS):
            self.config.export_video_format = VIDEO_FORMATS[fmt_idx]
        fps_idx = self._video_fps_row.get_selected()
        if 0 <= fps_idx < len(VIDEO_FPS_OPTIONS):
            self.config.export_video_fps = VIDEO_FPS_OPTIONS[fps_idx]
        self.config.export_video_duration_sec = float(self._video_dur_spin.get_value())
        self._schedule_save()

    def trigger_flip(self) -> None:
        if not self._renderer_ready:
            return
        self._webview.evaluate_javascript(
            "window.ClackEngine && window.ClackEngine.triggerFlip();",
            -1,
            None,
            None,
            None,
            None,
            None,
        )

    def _on_screensaver_clicked(self, _btn: Gtk.Button) -> None:
        self.config.save()
        ss = ScreensaverWindow(self._app, self.config)
        ss.present()

    def _on_wallpaper_clicked(self, _btn: Gtk.Button) -> None:
        self._show_toast("Live wallpaper via wlr-layer-shell is not yet wired.")

    def _on_export_clicked(self, _btn: Gtk.Button) -> None:
        dialog = Gtk.FileDialog()
        dialog.set_title("Export Split-Flap Image")
        dialog.set_initial_name(
            f"clack-{self.config.preset}-{self.config.export_resolution}.png"
        )

        png_filter = Gtk.FileFilter()
        png_filter.set_name("PNG Image")
        png_filter.add_pattern("*.png")
        jpg_filter = Gtk.FileFilter()
        jpg_filter.set_name("JPEG Image")
        jpg_filter.add_pattern("*.jpg")
        jpg_filter.add_pattern("*.jpeg")

        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(png_filter)
        filters.append(jpg_filter)
        dialog.set_filters(filters)

        dialog.save(self, None, self._on_export_dialog_done)

    def _on_export_dialog_done(self, dialog: Gtk.FileDialog, result) -> None:
        try:
            gfile = dialog.save_finish(result)
        except GLib.Error:
            return
        if gfile is None:
            return
        path_str = gfile.get_path()
        if not path_str:
            return
        out_path = Path(path_str)
        if out_path.suffix.lower() not in (".png", ".jpg", ".jpeg"):
            out_path = out_path.with_suffix(".png")

        self._show_toast(f"Rendering {self.config.export_resolution}...")
        export_board_image(
            self.config,
            out_path,
            resolution=self.config.export_resolution,
            fill_frame=self.config.export_fill_frame,
            margin_pct=self.config.export_margin_pct,
            on_done=lambda _ok, msg: self._show_toast(msg),
        )

    def _on_export_video_clicked(self, _btn: Gtk.Button) -> None:
        if self._export_busy:
            self._show_toast("A video export is already in progress.")
            return
        if not self.platform.has_ffmpeg:
            self._show_toast(self.platform.video_export_hint)
            return

        fmt = self.config.export_video_format
        dialog = Gtk.FileDialog()
        dialog.set_title("Export Split-Flap Video")
        dialog.set_initial_name(
            f"clack-{self.config.preset}-{self.config.export_resolution}.{fmt}"
        )

        vid_filter = Gtk.FileFilter()
        vid_filter.set_name(f"{fmt.upper()} Video")
        vid_filter.add_pattern(f"*.{fmt}")
        all_vid = Gtk.FileFilter()
        all_vid.set_name("MP4 / WebM Videos")
        all_vid.add_pattern("*.mp4")
        all_vid.add_pattern("*.webm")

        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(vid_filter)
        filters.append(all_vid)
        dialog.set_filters(filters)

        dialog.save(self, None, self._on_export_video_dialog_done)

    def _on_export_video_dialog_done(self, dialog: Gtk.FileDialog, result) -> None:
        try:
            gfile = dialog.save_finish(result)
        except GLib.Error:
            return
        if gfile is None:
            return
        path_str = gfile.get_path()
        if not path_str:
            return
        out_path = Path(path_str)
        if out_path.suffix.lower() not in (".mp4", ".webm"):
            out_path = out_path.with_suffix(f".{self.config.export_video_format}")

        self._export_busy = True
        self._export_cancel_event = threading.Event()
        self._export_vid_btn.set_sensitive(False)
        self._export_progress_label.set_text(f"Preparing {self.config.export_resolution} export...")
        self._export_progress_box.set_visible(True)

        def on_progress(msg: str) -> None:
            self._export_progress_label.set_text(msg)

        def on_done(_ok: bool, msg: str) -> None:
            self._export_busy = False
            self._export_cancel_event = None
            self._export_vid_btn.set_sensitive(self.platform.has_ffmpeg)
            self._export_progress_box.set_visible(False)
            self._show_toast(msg)

        export_board_video(
            self.config,
            out_path,
            resolution=self.config.export_resolution,
            fmt=out_path.suffix.lstrip("."),
            fps=self.config.export_video_fps,
            duration_sec=self.config.export_video_duration_sec,
            fill_frame=self.config.export_fill_frame,
            margin_pct=self.config.export_margin_pct,
            cancel_event=self._export_cancel_event,
            on_progress=on_progress,
            on_done=on_done,
        )

    def _on_export_cancel_clicked(self, _btn: Gtk.Button) -> None:
        if self._export_cancel_event is not None:
            self._export_cancel_event.set()
            self._export_progress_label.set_text("Cancelling...")
