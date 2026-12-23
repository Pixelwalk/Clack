#!/usr/bin/env bash
set -euo pipefail

echo "=== Clack Environment Check ==="

detect_distro() {
  local tokens=""
  if [[ -r /etc/os-release ]]; then
    tokens="$(grep -E '^(ID|ID_LIKE)=' /etc/os-release | cut -d= -f2- | tr -d '"' | tr '[:upper:]' '[:lower:]' | tr '\n' ' ')"
  fi

  if [[ "$tokens" =~ (fedora|rhel|centos|rocky|alma|nobara) ]]; then
    echo "fedora"
  elif [[ "$tokens" =~ (debian|ubuntu|linuxmint|pop|elementary|kali) ]]; then
    echo "debian"
  elif [[ "$tokens" =~ (arch|manjaro|endeavouros|cachyos|garuda) ]]; then
    echo "arch"
  elif [[ "$tokens" =~ (suse|opensuse|tumbleweed|leap) ]]; then
    echo "suse"
  elif command -v dnf >/dev/null 2>&1; then
    echo "fedora"
  elif command -v apt >/dev/null 2>&1; then
    echo "debian"
  elif command -v pacman >/dev/null 2>&1; then
    echo "arch"
  elif command -v zypper >/dev/null 2>&1; then
    echo "suse"
  else
    echo "unknown"
  fi
}

DISTRO="$(detect_distro)"
echo "distro family: $DISTRO"

install_cmd_for_keys() {
  local family="$1"
  shift
  local prefix=""
  local pkgs=()
  local key
  case "$family" in
    fedora)
      prefix="sudo dnf install"
      for key in "$@"; do
        case "$key" in
          python3) pkgs+=("python3") ;;
          gi) pkgs+=("python3-gobject") ;;
          gtk4) pkgs+=("gtk4") ;;
          adw) pkgs+=("libadwaita") ;;
          webkit) pkgs+=("webkitgtk6.0") ;;
          ffmpeg) pkgs+=("ffmpeg") ;;
        esac
      done
      ;;
    debian)
      prefix="sudo apt install"
      for key in "$@"; do
        case "$key" in
          python3) pkgs+=("python3") ;;
          gi) pkgs+=("python3-gi") ;;
          gtk4) pkgs+=("gir1.2-gtk-4.0") ;;
          adw) pkgs+=("gir1.2-adw-1") ;;
          webkit) pkgs+=("gir1.2-webkit-6.0") ;;
          ffmpeg) pkgs+=("ffmpeg") ;;
        esac
      done
      ;;
    arch)
      prefix="sudo pacman -S"
      for key in "$@"; do
        case "$key" in
          python3) pkgs+=("python") ;;
          gi) pkgs+=("python-gobject") ;;
          gtk4) pkgs+=("gtk4") ;;
          adw) pkgs+=("libadwaita") ;;
          webkit) pkgs+=("webkitgtk-6.0") ;;
          ffmpeg) pkgs+=("ffmpeg") ;;
        esac
      done
      ;;
    suse)
      prefix="sudo zypper install"
      for key in "$@"; do
        case "$key" in
          python3) pkgs+=("python3") ;;
          gi) pkgs+=("python3-gobject") ;;
          gtk4) pkgs+=("typelib-1_0-Gtk-4_0") ;;
          adw) pkgs+=("typelib-1_0-Adw-1") ;;
          webkit) pkgs+=("typelib-1_0-WebKit-6_0") ;;
          ffmpeg) pkgs+=("ffmpeg") ;;
        esac
      done
      ;;
    *)
      echo "  Fedora:        $(install_cmd_for_keys fedora "$@")"
      echo "  Debian/Ubuntu: $(install_cmd_for_keys debian "$@")"
      echo "  Arch:          $(install_cmd_for_keys arch "$@")"
      echo "  openSUSE:      $(install_cmd_for_keys suse "$@")"
      return
      ;;
  esac
  # Deduplicate while preserving order
  local uniq=()
  local item seen found
  for item in "${pkgs[@]}"; do
    found=0
    for seen in "${uniq[@]:-}"; do
      if [[ "$seen" == "$item" ]]; then
        found=1
        break
      fi
    done
    if [[ "$found" -eq 0 ]]; then
      uniq+=("$item")
    fi
  done
  echo "$prefix ${uniq[*]}"
}

if ! command -v python3 >/dev/null 2>&1; then
  echo "  [MISSING] python3"
  echo ""
  echo "Install missing packages with:"
  install_cmd_for_keys "$DISTRO" python3 gi gtk4 adw webkit
  exit 1
fi

echo "python3: $(python3 --version)"

python3 - "$DISTRO" <<'PY'
import shutil
import sys

sys.path.insert(0, ".")
try:
    from clack.platform import format_install_command
except Exception:
    format_install_command = None

family = sys.argv[1]
checks = [
    ("gi", None, "gi"),
    ("Gtk", "4.0", "gtk4"),
    ("Adw", "1", "adw"),
    ("Gdk", "4.0", "gtk4"),
    ("WebKit", "6.0", "webkit"),
]

missing_keys = []
for name, ver, key in checks:
    try:
        if name == "gi":
            import gi  # noqa: F401
        else:
            import gi
            gi.require_version(name, ver)
            __import__(f"gi.repository.{name}")
        label = f"{name} {ver}" if ver else name
        print(f"  [OK] {label}")
    except Exception as exc:
        label = f"{name} {ver}" if ver else name
        print(f"  [MISSING] {label} ({exc})")
        if key not in missing_keys:
            missing_keys.append(key)

ffmpeg = shutil.which("ffmpeg")
if ffmpeg:
    print(f"  [OK] ffmpeg ({ffmpeg}) [optional: MP4/WebM export]")
else:
    print("  [WARN] ffmpeg not found [optional for MP4/WebM export]")
    if format_install_command:
        print(f"         Install with: {format_install_command(['ffmpeg'], family)}")
    else:
        print("         Install ffmpeg with your distro package manager.")

if missing_keys:
    print("\nInstall missing required packages with:")
    if format_install_command:
        print(f"  {format_install_command(missing_keys, family)}")
    else:
        print("  Install python3-gobject, gtk4, libadwaita, and webkitgtk-6.0.")
    sys.exit(1)

print("\nAll required dependencies are available.")
PY
