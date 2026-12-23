"""Adw.Application entry point for Clack."""

from __future__ import annotations

import sys

from . import __app_id__
from .config import ClackConfig


def _check_gui_dependencies() -> bool:
    """Verify GTK4, Libadwaita, and WebKitGTK 6.0 GI typelibs are available."""
    from .platform import detect_distro_family, format_install_command

    missing_keys: list[str] = []
    missing_labels: list[str] = []
    try:
        import gi
    except ImportError:
        missing_keys.extend(["gi", "gtk4", "adw", "webkit"])
        missing_labels.append("PyGObject (gi)")
    else:
        checks = [
            ("Gtk", "4.0", "gtk4"),
            ("Adw", "1", "adw"),
            ("WebKit", "6.0", "webkit"),
            ("Gdk", "4.0", "gtk4"),
        ]
        for ns, ver, key in checks:
            try:
                gi.require_version(ns, ver)
                __import__(f"gi.repository.{ns}")
            except (ImportError, ValueError):
                missing_labels.append(f"{ns}-{ver}")
                if key not in missing_keys:
                    missing_keys.append(key)

    if missing_keys:
        family = detect_distro_family()
        print("ERROR: Missing required GUI dependencies for Clack:", file=sys.stderr)
        for item in missing_labels:
            print(f"  - {item}", file=sys.stderr)
        print(
            f"\nInstall them for your system ({family}) with:\n"
            f"  {format_install_command(missing_keys, family)}\n",
            file=sys.stderr,
        )
        return False
    return True


def run(argv: list[str] | None = None) -> int:
    """Launch Clack configurator or fullscreen screensaver mode."""
    args = list(sys.argv[1:] if argv is None else argv)
    screensaver_mode = "--screensaver" in args
    filtered_args = [sys.argv[0]] + [a for a in args if a != "--screensaver"]

    if not _check_gui_dependencies():
        return 1

    import gi

    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import Adw, GLib

    GLib.set_application_name("Clack")
    GLib.set_prgname("clack")

    from .window import ClackWindow, ScreensaverWindow

    class ClackApp(Adw.Application):
        def __init__(self, launch_screensaver: bool) -> None:
            super().__init__(application_id=__app_id__)
            self._launch_screensaver = launch_screensaver
            self._config = ClackConfig.load()

        def do_activate(self) -> None:
            win = self.props.active_window
            if win is None:
                if self._launch_screensaver:
                    win = ScreensaverWindow(self, self._config)
                else:
                    win = ClackWindow(self, self._config)
            win.present()

    app = ClackApp(launch_screensaver=screensaver_mode)
    return int(app.run(filtered_args))


if __name__ == "__main__":
    raise SystemExit(run())
