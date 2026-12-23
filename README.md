# Clack

A Solari / split-flap display generator and live screensaver app for Linux (Fedora first, cross-distro compatible). Built with Python 3, GTK4, Libadwaita, and WebKitGTK 6.0. Runs completely offline with zero external network or CDN dependencies.

## Features

### Phase 1
- **Authentic 3D split-flap renderer** (`clack/renderer/`):
  - Top/bottom hinged tiles with center seam, bevels, subtle inner shadows, and falling-flap `rotateX` animation with dynamic brightness shading.
  - Sequential character drum stepper (`ClackEngine.setConfig`, `setContent`, `triggerFlip`, `renderImmediate`, `getState`).
  - Three built-in presets: **Minimal**, **Status Board**, and **Airport**.
- **Native GTK4 + Libadwaita configurator** (`clack/window.py`) with live preview, preset selector, color pickers, flip speed/stagger sliders, grid size controls, fullscreen cursor-hidden screensaver mode, and DE/Wayland `wlr-layer-shell` detection.

### Phase 2
- **Per-preset edit preservation**: `user_content_by_preset` in `~/.config/clack/config.json` keeps your edits when switching presets; use **Reset to Default** (with confirmation dialog) to restore sample data for the active preset only.
- **Status Board layout fix & truncation indicator**: Widened default Status Board columns (`cols=30`, status width `>= 8`) so labels like `BOARDING` fit cleanly, plus a live warning indicator whenever any row/field exceeds its tile width.
- **Proportional 1080p / 1440p / 4K export scaling**: Removed the fixed tile-width cap so exports scale proportionally to the target resolution, with **Fill Frame** and **Margin (%)** controls.
- **Configurable refresh / repeat cadence**: Choose **Manual**, **Interval (seconds)**, or **Repeats per Minute** (e.g., `0.5`, `1`, `2`, `4`, or custom) with live timers that pause cleanly when hidden or closed.
- **Live clock & date tokens**: Supported in both Minimal text and structured columns:
  - `{HH:MM}`, `{HH:MM:SS}`, `{TIME}`, `{DATE}`, `{DAY}`, `{MONTH}`
  - Only tiles whose resolved character changes flip on clock ticks.
- **Animated video export (MP4 / WebM)**: Configure format, FPS (`15`, `24`, `30`, `60`), duration, and resolution (`1080p` / `1440p` / `4K`), encoded via `ffmpeg`.

## Dependencies (Cross-Distro)

Required (Python 3, PyGObject, GTK4, Libadwaita, WebKitGTK 6.0):

| Distro | Install Command |
| :--- | :--- |
| **Fedora** | `sudo dnf install python3 python3-gobject gtk4 libadwaita webkitgtk6.0` |
| **Ubuntu / Debian** | `sudo apt install python3 python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 gir1.2-webkit-6.0` |
| **Arch Linux** | `sudo pacman -S python python-gobject gtk4 libadwaita webkitgtk-6.0` |
| **openSUSE** | `sudo zypper install python3 python3-gobject typelib-1_0-Gtk-4_0 typelib-1_0-Adw-1 typelib-1_0-WebKit-6_0` |

Optional (for animated MP4/WebM video export): install `ffmpeg` via your distro package manager.

### Flatpak (Universal)

A Flatpak manifest is included at [packaging/com.clack.app.yml](packaging/com.clack.app.yml) targeting `org.gnome.Platform` / `org.gnome.Sdk` (which bundles GTK4, Libadwaita, and WebKitGTK 6.0).

## Idle Screensaver Setup by Desktop

- **GNOME**: Run `./scripts/install_gnome_screensaver.sh --install` (see below).
- **KDE Plasma**: *System Settings → Power Management → Run Script* on idle → `clack --screensaver`.
- **Hyprland / Sway**: Add `timeout 300 'clack --screensaver'` in `hypridle.conf` or `swayidle -w timeout 300 'clack --screensaver'`.
- **X11**: Configure `xscreensaver` or an autostart idle helper (e.g., `xautolock -time 5 -locker "clack --screensaver"`).

## Usage

Use the `./dev` launcher script from the project root:

```bash
./dev              # Launch the configurator app
./dev check        # Verify dependencies, Python compilation, and renderer assets
./dev screensaver  # Launch frameless fullscreen cursor-hidden board
./dev status       # Print file tree, milestone status, and git status
```

## Fedora Desktop Installation & Packaging

### Local User Install (with Desktop Entry & Custom Icon)

Install Clack into your user launcher, application grid, and `hicolor` icon theme:

```bash
./scripts/install_local.sh --install    # Install ~/.local/bin/clack, desktop entry, and icons
./scripts/install_local.sh --status     # Check installed files
./scripts/install_local.sh --uninstall  # Cleanly remove launcher, desktop entry, and icons
```

Scaled icons (`48`–`512` px) are generated from `clack icon.png` under `packaging/icons/hicolor/*/apps/com.clack.app.png`. The launcher supports both normal mode (`clack`) and screensaver mode (`clack --screensaver`).

### RPM Spec (Optional)

A Fedora RPM spec is included at [packaging/clack.spec](packaging/clack.spec) declaring `python3`, `python3-gobject`, `gtk4`, `libadwaita`, `webkitgtk6.0`, and `Recommends: ffmpeg` for building an RPM with `rpmbuild`.

## Fedora / GNOME Idle Screensaver Integration

Fedora Workstation's GNOME Settings does **not** include a screensaver picker — modern GNOME only ships screen blanking and lock screen settings, and GNOME Shell does not expose a native third-party screensaver plugin API.

To run Clack automatically on idle without keeping the configurator window open, use the included helper script, which installs a desktop launcher and a lightweight `systemd --user` watcher powered by `org.gnome.Mutter.IdleMonitor` D-Bus:

```bash
# Install and enable (default idle timeout: 300 seconds / 5 minutes)
./scripts/install_gnome_screensaver.sh --install

# Or customize the idle timeout (e.g., 120 seconds)
CLACK_IDLE_SECONDS=120 ./scripts/install_gnome_screensaver.sh --install

# Check status
./scripts/install_gnome_screensaver.sh --status

# Remove service, watcher script, and desktop entry
./scripts/install_gnome_screensaver.sh --uninstall
```

You can still test screensaver mode instantly at any time from the in-app fullscreen icon button or via `./dev screensaver`.

## Project Layout

```text
Clack/
  dev                      # Executable dev launcher script
  clack/
    __init__.py
    app.py                 # Adw.Application entry point (--screensaver support)
    window.py              # GTK4/Libadwaita configurator + screensaver windows
    config.py              # Dataclass + JSON persistence + per-preset edits
    presets.py             # minimal, status, airport preset definitions
    exporter.py            # Offscreen PNG/JPG & animated MP4/WebM exporter
    platform.py            # DE / Wayland / wlr-layer-shell / ffmpeg detection
    renderer/
      index.html           # Single-page split-flap renderer (offline)
      style.css            # 3D perspective split-flap CSS, hinges, bevels, gloss
      engine.js            # Character drum stepper, clock tokens, ClackEngine API
  scripts/
    check_env.sh           # Checks gtk4, libadwaita, webkitgtk-6.0, python3-gobject, ffmpeg
  README.md
```

## Milestones

### Phase 1
- [x] Repository scaffold & `./dev` launcher
- [x] Config dataclass & JSON persistence
- [x] Core split-flap renderer with 3 presets (`minimal`, `status`, `airport`)
- [x] Native GTK4 + Libadwaita configurator UI with live preview
- [x] Offscreen PNG/JPG exporter & fullscreen screensaver mode
- [x] DE / Wayland / `wlr-layer-shell` detection

### Phase 2
- [x] Per-preset edit preservation + explicit Reset to Default confirmation
- [x] Status Board width fix (`BOARDING`) + live truncation indicator
- [x] Proportional 1080p / 1440p / 4K export scaling + Fill Frame / Margin controls
- [x] Configurable refresh / repeat frequency (Manual, Interval, RPM)
- [x] Live clock & date tokens with minimal changed-tile updates
- [x] Animated MP4/WebM video export via `ffmpeg`
