Name:           clack
Version:        0.1.0
Release:        1%{?dist}
Summary:        Solari / split-flap display generator and live screensaver for Linux

License:        MIT
URL:            https://example.invalid/clack
Source0:        %{name}-%{version}.tar.gz

BuildArch:      noarch

BuildRequires:  python3-devel
BuildRequires:  desktop-file-utils

Requires:       python3
Requires:       python3-gobject
Requires:       gtk4
Requires:       libadwaita
Requires:       webkitgtk6.0
Recommends:     ffmpeg

%description
Clack is a Solari / split-flap display generator and live screensaver built
with Python 3, GTK4, Libadwaita, and WebKitGTK 6.0. It runs fully offline
with presets for Minimal, Status Board, Airport, and Calendar & Clock boards,
dynamic clock/date tokens, high-DPI image export, and optional animated
MP4/WebM video export via ffmpeg.

%prep
%autosetup

%build
# Pure Python + static web assets; no compilation step required.

%install
# Install application package and renderer assets
install -d %{buildroot}%{_datadir}/%{name}/clack/renderer
install -m 0644 clack/*.py %{buildroot}%{_datadir}/%{name}/clack/
install -m 0644 clack/renderer/* %{buildroot}%{_datadir}/%{name}/clack/renderer/

# Install launcher wrapper
install -d %{buildroot}%{_bindir}
cat >%{buildroot}%{_bindir}/clack <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
PYTHONPATH="%{_datadir}/clack${PYTHONPATH:+:$PYTHONPATH}" exec python3 -m clack.app "$@"
EOF
chmod 0755 %{buildroot}%{_bindir}/clack

# Install desktop entry
install -d %{buildroot}%{_datadir}/applications
install -m 0644 packaging/com.clack.app.desktop %{buildroot}%{_datadir}/applications/com.clack.app.desktop

# Install hicolor icons
for size in 48 64 128 256 512; do
  if [ -f "packaging/icons/hicolor/${size}x${size}/apps/com.clack.app.png" ]; then
    install -D -m 0644 \
      "packaging/icons/hicolor/${size}x${size}/apps/com.clack.app.png" \
      "%{buildroot}%{_datadir}/icons/hicolor/${size}x${size}/apps/com.clack.app.png"
  fi
done

%check
desktop-file-validate %{buildroot}%{_datadir}/applications/com.clack.app.desktop

%files
%doc README.md
%{_bindir}/clack
%{_datadir}/%{name}/
%{_datadir}/applications/com.clack.app.desktop
%{_datadir}/icons/hicolor/*/apps/com.clack.app.png

%changelog
* Wed Dec 23 2026 Clack Maintainers - 0.1.0-1
- Initial Fedora RPM spec for Clack
