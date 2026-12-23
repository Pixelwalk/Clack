"""Desktop environment, distro, Wayland / layer-shell, and media tool detection."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import shutil


DISTRO_PACKAGES: dict[str, dict[str, str]] = {
    "fedora": {
        "cmd": "sudo dnf install",
        "python3": "python3",
        "gi": "python3-gobject",
        "gtk4": "gtk4",
        "adw": "libadwaita",
        "webkit": "webkitgtk6.0",
        "ffmpeg": "ffmpeg",
    },
    "debian": {
        "cmd": "sudo apt install",
        "python3": "python3",
        "gi": "python3-gi",
        "gtk4": "gir1.2-gtk-4.0",
        "adw": "gir1.2-adw-1",
        "webkit": "gir1.2-webkit-6.0",
        "ffmpeg": "ffmpeg",
    },
    "arch": {
        "cmd": "sudo pacman -S",
        "python3": "python",
        "gi": "python-gobject",
        "gtk4": "gtk4",
        "adw": "libadwaita",
        "webkit": "webkitgtk-6.0",
        "ffmpeg": "ffmpeg",
    },
    "suse": {
        "cmd": "sudo zypper install",
        "python3": "python3",
        "gi": "python3-gobject",
        "gtk4": "typelib-1_0-Gtk-4_0",
        "adw": "typelib-1_0-Adw-1",
        "webkit": "typelib-1_0-WebKit-6_0",
        "ffmpeg": "ffmpeg",
    },
}


@dataclass(frozen=True)
class PlatformInfo:
    desktop: str
    session_type: str
    distro_family: str
    is_wayland: bool
    is_gnome: bool
    is_kde: bool
    is_wlroots: bool
    supports_layer_shell: bool
    live_wallpaper_reason: str
    ffmpeg_path: str | None
    has_ffmpeg: bool
    video_export_hint: str


_WLROOTS_DESKTOPS = (
    "sway",
    "hyprland",
    "river",
    "wayfire",
    "labwc",
    "niri",
    "wlroots",
)


def detect_distro_family() -> str:
    """Detect Linux distro family from /etc/os-release or available package managers."""
    os_release = Path("/etc/os-release")
    tokens = ""
    if os_release.is_file():
        try:
            for line in os_release.read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.startswith(("ID=", "ID_LIKE=")):
                    tokens += " " + line.split("=", 1)[1].strip().strip('"').lower()
        except OSError:
            pass

    if any(k in tokens for k in ("fedora", "rhel", "centos", "rocky", "alma", "nobara")):
        return "fedora"
    if any(k in tokens for k in ("debian", "ubuntu", "linuxmint", "pop", "elementary", "kali")):
        return "debian"
    if any(k in tokens for k in ("arch", "manjaro", "endeavouros", "cachyos", "garuda")):
        return "arch"
    if any(k in tokens for k in ("suse", "opensuse", "tumbleweed", "leap")):
        return "suse"

    if shutil.which("dnf"):
        return "fedora"
    if shutil.which("apt"):
        return "debian"
    if shutil.which("pacman"):
        return "arch"
    if shutil.which("zypper"):
        return "suse"
    return "unknown"


def format_install_command(missing_keys: list[str], family: str | None = None) -> str:
    """Return an install command for the detected distro family."""
    fam = family or detect_distro_family()
    if fam in DISTRO_PACKAGES:
        spec = DISTRO_PACKAGES[fam]
        pkgs: list[str] = []
        for key in missing_keys:
            pkg = spec.get(key)
            if pkg and pkg not in pkgs:
                pkgs.append(pkg)
        if pkgs:
            return f"{spec['cmd']} {' '.join(pkgs)}"
    return (
        "Install using your distro package manager: "
        f"Fedora: {format_install_command(missing_keys, 'fedora')} | "
        f"Debian/Ubuntu: {format_install_command(missing_keys, 'debian')} | "
        f"Arch: {format_install_command(missing_keys, 'arch')} | "
        f"openSUSE: {format_install_command(missing_keys, 'suse')}"
    )


def _has_layer_shell_binding() -> bool:
    """Return True if Gtk4LayerShell GI typelib is importable."""
    try:
        import gi

        gi.require_version("Gtk4LayerShell", "1.0")
        __import__("gi.repository.Gtk4LayerShell")
        return True
    except (ImportError, ValueError):
        return False


def detect_platform() -> PlatformInfo:
    """Inspect environment variables to determine DE, distro, layer-shell, and ffmpeg support."""
    xdg_desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").strip()
    desktop_session = os.environ.get("DESKTOP_SESSION", "").strip()
    session_type = os.environ.get("XDG_SESSION_TYPE", "").strip().lower()
    if not session_type:
        session_type = "wayland" if os.environ.get("WAYLAND_DISPLAY") else "x11"

    distro_family = detect_distro_family()
    combined = f"{xdg_desktop}:{desktop_session}".lower()
    is_wayland = session_type == "wayland" or bool(os.environ.get("WAYLAND_DISPLAY"))
    is_gnome = "gnome" in combined or "ubuntu" in combined or "pantheon" in combined
    is_kde = "kde" in combined or "plasma" in combined
    is_wlroots = any(name in combined for name in _WLROOTS_DESKTOPS)

    has_layer_shell = _has_layer_shell_binding()

    if is_gnome:
        supports_layer_shell = False
        reason = (
            "Live wallpaper is unavailable on GNOME because GNOME Shell "
            "does not support wlr-layer-shell. Use Launch Screensaver or Export Image instead."
        )
    elif is_wayland and is_wlroots and has_layer_shell:
        supports_layer_shell = True
        reason = "wlr-layer-shell detected and ready for live wallpaper."
    elif is_wayland and is_wlroots and not has_layer_shell:
        supports_layer_shell = False
        reason = (
            "wlroots compositor detected, but gtk4-layer-shell bindings are missing."
        )
    elif is_kde:
        supports_layer_shell = False
        reason = (
            "Live wallpaper requires wlr-layer-shell, which is not enabled out of the box "
            "on this KDE Plasma session. Use Launch Screensaver or Export Image instead."
        )
    else:
        supports_layer_shell = False
        reason = (
            "Live wallpaper requires a Wayland compositor with wlr-layer-shell support. "
            "Use Launch Screensaver or Export Image instead."
        )

    ffmpeg_path = shutil.which("ffmpeg")
    has_ffmpeg = ffmpeg_path is not None
    if has_ffmpeg:
        video_hint = f"ffmpeg ready ({ffmpeg_path})"
    else:
        install_cmd = format_install_command(["ffmpeg"], distro_family)
        video_hint = f"Install ffmpeg for MP4/WebM export: {install_cmd}"

    return PlatformInfo(
        desktop=xdg_desktop or desktop_session or "Unknown",
        session_type=session_type,
        distro_family=distro_family,
        is_wayland=is_wayland,
        is_gnome=is_gnome,
        is_kde=is_kde,
        is_wlroots=is_wlroots,
        supports_layer_shell=supports_layer_shell,
        live_wallpaper_reason=reason,
        ffmpeg_path=ffmpeg_path,
        has_ffmpeg=has_ffmpeg,
        video_export_hint=video_hint,
    )
