#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP_DESKTOP="$HOME/.local/share/applications/com.clack.app.desktop"
WATCHER_BIN="$HOME/.local/bin/clack-idle-watcher"
SERVICE_DIR="$HOME/.config/systemd/user"
SERVICE_FILE="$SERVICE_DIR/clack-screensaver.service"
IDLE_SECONDS="${CLACK_IDLE_SECONDS:-300}"

action="${1:---install}"

install_integration() {
  mkdir -p "$HOME/.local/share/applications" "$HOME/.local/bin" "$SERVICE_DIR"

  cat >"$APP_DESKTOP" <<EOF
[Desktop Entry]
Type=Application
Name=Clack
Comment=Solari / split-flap display generator and screensaver
Exec=$ROOT_DIR/dev
Terminal=false
Categories=Utility;Graphics;
StartupWMClass=clack
EOF

  cat >"$WATCHER_BIN" <<'PY'
#!/usr/bin/env python3
"""Lightweight GNOME Mutter idle watcher that launches Clack screensaver mode."""

from __future__ import annotations

import os
import subprocess
import sys
import time


def get_idle_ms() -> int | None:
    """Query org.gnome.Mutter.IdleMonitor.GetIdletime via Gio D-Bus."""
    try:
        from gi.repository import Gio, GLib

        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        result = bus.call_sync(
            "org.gnome.Mutter.IdleMonitor",
            "/org/gnome/Mutter/IdleMonitor/Core",
            "org.gnome.Mutter.IdleMonitor",
            "GetIdletime",
            None,
            GLib.VariantType("(t)"),
            Gio.DBusCallFlags.NONE,
            1000,
            None,
        )
        return int(result.unpack()[0])
    except Exception:
        return None


def main() -> int:
    root_dir = os.environ.get("CLACK_ROOT_DIR", "")
    dev_script = os.path.join(root_dir, "dev") if root_dir else ""
    idle_seconds = max(10, int(os.environ.get("CLACK_IDLE_SECONDS", "300")))
    idle_threshold_ms = idle_seconds * 1000
    poll_sec = 5.0

    if not dev_script or not os.path.isfile(dev_script):
        print(f"clack-idle-watcher: invalid CLACK_ROOT_DIR={root_dir!r}", file=sys.stderr)
        return 1

    proc: subprocess.Popen | None = None
    launched_for_current_idle = False

    while True:
        # Clean up finished screensaver process
        if proc is not None and proc.poll() is not None:
            proc = None

        idle_ms = get_idle_ms()
        if idle_ms is None:
            time.sleep(poll_sec)
            continue

        if idle_ms < idle_threshold_ms:
            launched_for_current_idle = False
        elif not launched_for_current_idle and proc is None:
            launched_for_current_idle = True
            proc = subprocess.Popen(
                [dev_script, "screensaver"],
                cwd=root_dir,
            )

        time.sleep(poll_sec)


if __name__ == "__main__":
    raise SystemExit(main())
PY
  chmod +x "$WATCHER_BIN"

  cat >"$SERVICE_FILE" <<EOF
[Unit]
Description=Clack Split-Flap Idle Screensaver Watcher
After=graphical-session.target
PartOf=graphical-session.target

[Service]
Type=simple
Environment=CLACK_ROOT_DIR=$ROOT_DIR
Environment=CLACK_IDLE_SECONDS=$IDLE_SECONDS
ExecStart=$WATCHER_BIN
Restart=on-failure
RestartSec=10

[Install]
WantedBy=graphical-session.target
EOF

  echo "Installed desktop entry: $APP_DESKTOP"
  echo "Installed idle watcher:  $WATCHER_BIN"
  echo "Installed user service:  $SERVICE_FILE (idle timeout: ${IDLE_SECONDS}s)"

  if command -v systemctl >/dev/null 2>&1; then
    if systemctl --user daemon-reload >/dev/null 2>&1; then
      systemctl --user enable --now clack-screensaver.service
      echo "Enabled and started clack-screensaver.service"
    else
      echo "Note: Could not reach systemd user bus. Enable later with:"
      echo "  systemctl --user daemon-reload && systemctl --user enable --now clack-screensaver.service"
    fi
  fi
}

uninstall_integration() {
  if command -v systemctl >/dev/null 2>&1; then
    systemctl --user disable --now clack-screensaver.service >/dev/null 2>&1 || true
  fi
  rm -f "$SERVICE_FILE" "$WATCHER_BIN" "$APP_DESKTOP"
  if command -v systemctl >/dev/null 2>&1; then
    systemctl --user daemon-reload >/dev/null 2>&1 || true
  fi
  echo "Removed Clack GNOME screensaver integration files and disabled service."
}

status_integration() {
  echo "=== Clack GNOME Screensaver Integration Status ==="
  for path in "$APP_DESKTOP" "$WATCHER_BIN" "$SERVICE_FILE"; do
    if [[ -e "$path" ]]; then
      echo "  [OK] $path"
    else
      echo "  [NOT INSTALLED] $path"
    fi
  done
  if command -v systemctl >/dev/null 2>&1; then
    echo ""
    systemctl --user status clack-screensaver.service --no-pager 2>&1 || true
  fi
}

case "$action" in
  --install|-i)
    install_integration
    ;;
  --uninstall|-u)
    uninstall_integration
    ;;
  --status|-s)
    status_integration
    ;;
  *)
    echo "Usage: $0 [--install|--uninstall|--status]" >&2
    echo "Set CLACK_IDLE_SECONDS (default 300) before --install to customize timeout." >&2
    exit 1
    ;;
esac
