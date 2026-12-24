# Clack

A Solari / split-flap display generator and live screensaver app for Linux. Built with Python 3, GTK4, Libadwaita, and WebKitGTK 6.0, Clack runs completely offline with zero external network or CDN dependencies.

<img width="2116" height="1209" alt="image" src="https://github.com/user-attachments/assets/772d42ab-0860-43eb-8caa-14c4ebb0add4" />
<img width="2116" height="1209" alt="image" src="https://github.com/user-attachments/assets/14dfdf3d-ffde-4e78-ab80-42935cf45916" />
<img width="2116" height="1209" alt="image" src="https://github.com/user-attachments/assets/ca6496ac-0635-4c27-a9b8-56789d0f4f07" />
<img width="2116" height="1209" alt="image" src="https://github.com/user-attachments/assets/20146d96-6626-41f6-bb4d-9e06a7a1eb16" />

## Features

- **Authentic 3D split-flap animation**: Top/bottom hinged tiles with center seams, bevels, subtle inner shadows, and falling-flap `rotateX` animation stepping sequentially through a configurable character drum.
- **Four built-in presets**:
  - **Minimal** — centered plain text / matrix display.
  - **Status Board** — departure-style board with color-coded status indicator flaps (`ok`, `warn`, `alert`) and live truncation warnings.
  - **Airport** — classic high-contrast yellow/amber-on-black tabular Solari board.
  - **Clock & Calendar** — live time, day, month, and year board.
- **Live preview & customization**:
  - Independent color pickers for background, tiles, text, accent/header, header title, header icon, and status indicators.
  - Selectable inline SVG transport icons (`plane`, `train`, `bus`, `ferry`, `rocket`, or `none`).
  - Adjustable grid dimensions (rows/columns), flip speed, and stagger delay.
  - Per-preset edit persistence with an explicit **Reset to Default** confirmation.
- **Dynamic clock & date tokens**: Use `{HH:MM}`, `{HH:MM:SS}`, `{TIME}`, `{DATE}`, `{DAY}`, `{MONTH}`, and `{YEAR}` in text or structured rows. Only tiles whose resolved character changes flip on each tick.
- **Configurable refresh cadence**: Manual, interval (seconds), or repeats per minute (`rpm`).
- **Image & video export**:
  - Export crisp PNG/JPG images at `1920x1080`, `2560x1440`, or `3840x2160` with proportional scaling, **Fill Frame**, and **Margin (%)** controls.
  - Export animated MP4 or WebM videos (`15`/`24`/`30`/`60` FPS) via `ffmpeg`, with automatic encoder selection (`libx264`, `libopenh264`, `libvpx-vp9`, etc.).
- **Screensaver mode**: Frameless, fullscreen, cursor-hidden mode triggered on idle or directly from the app.

## Requirements

Required packages: **Python 3**, **PyGObject**, **GTK4**, **Libadwaita**, and **WebKitGTK 6.0**.

| Distro | Install Command |
| :--- | :--- |
| **Fedora** | `sudo dnf install python3 python3-gobject gtk4 libadwaita webkitgtk6.0` |
| **Ubuntu / Debian** | `sudo apt install python3 python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 gir1.2-webkit-6.0` |
| **Arch Linux** | `sudo pacman -S python python-gobject gtk4 libadwaita webkitgtk-6.0` |
| **openSUSE** | `sudo zypper install python3 python3-gobject typelib-1_0-Gtk-4_0 typelib-1_0-Adw-1 typelib-1_0-WebKit-6_0` |

**Optional** (for MP4/WebM video export): install `ffmpeg` via your distro's package manager.

## Installation

### Local Desktop Install

Install Clack into your user launcher (`~/.local/bin/clack`), application menu, and `hicolor` icon theme:

./scripts/install_local.sh --install

Check status or uninstall cleanly:

./scripts/install_local.sh --status
./scripts/install_local.sh --uninstall

### Packaging

- **Flatpak**: A manifest is provided at [packaging/com.clack.app.yml](packaging/com.clack.app.yml) targeting `org.gnome.Platform` / `org.gnome.Sdk`.
- **RPM (Fedora)**: A spec file is provided at [packaging/clack.spec](packaging/clack.spec) for building an RPM with `rpmbuild`.

## Running

Once installed, launch **Clack** from your application menu or run `clack` in a terminal (`clack --screensaver` for fullscreen screensaver mode).

From the repository root, you can also run:

./dev              # Launch the app
./dev screensaver  # Launch fullscreen screensaver mode
./dev check        # Verify dependencies and syntax

## Screensaver / Idle Setup

Clack's screensaver mode works across Linux desktops. Automatic idle triggering depends on your desktop environment:

- **GNOME**: GNOME Settings does not include a built-in screensaver picker. Use the included `systemd --user` idle watcher (powered by `org.gnome.Mutter.IdleMonitor`):
  ./scripts/install_gnome_screensaver.sh --install
  # Optional custom timeout (default: 300s):
  CLACK_IDLE_SECONDS=120 ./scripts/install_gnome_screensaver.sh --install
  # Status / uninstall:
  ./scripts/install_gnome_screensaver.sh --status
  ./scripts/install_gnome_screensaver.sh --uninstall
- **KDE Plasma**: *System Settings → Power Management → Run Script* on idle → `clack --screensaver`.
- **Hyprland / Sway**: Add `timeout 300 'clack --screensaver'` to `hypridle.conf` or `swayidle -w timeout 300 'clack --screensaver'`.
- **X11**: Configure `xscreensaver` or an autostart helper such as `xautolock -time 5 -locker "clack --screensaver"`.

