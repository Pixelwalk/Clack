#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP_ID="com.clack.app"
XDG_DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
LAUNCHER_BIN="$HOME/.local/bin/clack"
DESKTOP_DST="$XDG_DATA_HOME/applications/${APP_ID}.desktop"
ICON_THEME_DIR="$XDG_DATA_HOME/icons/hicolor"
PACKAGING_DIR="$ROOT_DIR/packaging"
SIZES=(48 64 128 256 512)

action="${1:---install}"

install_local() {
  # Run cross-distro dependency check before installing
  if [[ -f "$ROOT_DIR/scripts/check_env.sh" ]]; then
    if ! bash "$ROOT_DIR/scripts/check_env.sh"; then
      echo ""
      echo "Please install the missing required dependencies above and re-run:"
      echo "  ./scripts/install_local.sh --install"
      exit 1
    fi
    echo ""
  fi

  mkdir -p "$HOME/.local/bin" "$XDG_DATA_HOME/applications"

  # 1. Install wrapper launcher supporting --screensaver and arbitrary flags
  cat >"$LAUNCHER_BIN" <<EOF
#!/usr/bin/env bash
set -euo pipefail
cd "$ROOT_DIR"
exec python3 -m clack.app "\$@"
EOF
  chmod +x "$LAUNCHER_BIN"

  # 2. Install hicolor icons (falling back to original "clack icon.png" if needed)
  local installed_any_icon=0
  for size in "${SIZES[@]}"; do
    local src="$PACKAGING_DIR/icons/hicolor/${size}x${size}/apps/${APP_ID}.png"
    if [[ -f "$src" ]]; then
      mkdir -p "$ICON_THEME_DIR/${size}x${size}/apps"
      cp -f "$src" "$ICON_THEME_DIR/${size}x${size}/apps/${APP_ID}.png"
      installed_any_icon=1
    fi
  done

  if [[ "$installed_any_icon" -eq 0 ]]; then
    local fallback_src="$ROOT_DIR/clack icon.png"
    if [[ -f "$PACKAGING_DIR/icons/${APP_ID}.png" ]]; then
      fallback_src="$PACKAGING_DIR/icons/${APP_ID}.png"
    fi
    if [[ -f "$fallback_src" ]]; then
      mkdir -p "$ICON_THEME_DIR/512x512/apps"
      cp -f "$fallback_src" "$ICON_THEME_DIR/512x512/apps/${APP_ID}.png"
      installed_any_icon=1
    else
      echo "WARNING: No icon file found (expected 'clack icon.png' or packaging/icons/${APP_ID}.png)." >&2
    fi
  fi

  # 3. Install desktop entry pointing Exec to the installed launcher path
  sed "s|^Exec=.*|Exec=$LAUNCHER_BIN|" \
    "$PACKAGING_DIR/${APP_ID}.desktop" >"$DESKTOP_DST"

  # 4. Refresh desktop & icon caches if tools are available
  if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -f -t "$ICON_THEME_DIR" >/dev/null 2>&1 || true
  fi
  if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$XDG_DATA_HOME/applications" >/dev/null 2>&1 || true
  fi

  echo "Installed Clack locally:"
  echo "  Launcher: $LAUNCHER_BIN"
  echo "  Desktop:  $DESKTOP_DST"
  echo "  Icons:    $ICON_THEME_DIR/*/apps/${APP_ID}.png"
  echo ""
  echo "Make sure ~/.local/bin is in your PATH to run 'clack' from a terminal."
  echo "To uninstall cleanly, run:"
  echo "  ./scripts/install_local.sh --uninstall"
}

uninstall_local() {
  rm -f "$LAUNCHER_BIN" "$DESKTOP_DST"
  for size in "${SIZES[@]}"; do
    rm -f "$ICON_THEME_DIR/${size}x${size}/apps/${APP_ID}.png"
  done

  if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -f -t "$ICON_THEME_DIR" >/dev/null 2>&1 || true
  fi
  if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$XDG_DATA_HOME/applications" >/dev/null 2>&1 || true
  fi

  echo "Removed local Clack launcher, desktop entry, and icons."
}

status_local() {
  echo "=== Clack Local Install Status ==="
  for path in "$LAUNCHER_BIN" "$DESKTOP_DST"; do
    if [[ -e "$path" ]]; then
      echo "  [OK] $path"
    else
      echo "  [NOT INSTALLED] $path"
    fi
  done
  for size in "${SIZES[@]}"; do
    local icon="$ICON_THEME_DIR/${size}x${size}/apps/${APP_ID}.png"
    if [[ -e "$icon" ]]; then
      echo "  [OK] $icon"
    fi
  done
}

case "$action" in
  --install|-i)
    install_local
    ;;
  --uninstall|-u)
    uninstall_local
    ;;
  --status|-s)
    status_local
    ;;
  *)
    echo "Usage: $0 [--install|--uninstall|--status]" >&2
    exit 1
    ;;
esac
