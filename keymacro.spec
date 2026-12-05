%bcond check 1

Name:           keymacro
Version:        0.1.0
Release:        1%{?dist}
Summary:        GTK4 keyboard and mouse macro tool with randomized delays for Fedora

License:        MIT
URL:            https://github.com/tuberken/keymacro-fedora
Source0:        %{url}/archive/v%{version}/keymacro-fedora-%{version}.tar.gz

BuildArch:      noarch
BuildRequires:  python3-rpm-macros
BuildRequires:  python3-devel
%if %{with check}
BuildRequires:  python3-evdev
%endif

Requires:       python3
Requires:       python3-gobject
Requires:       gtk4
Requires:       libadwaita
Requires:       python3-evdev

%description
A lightweight GTK4 + Libadwaita keyboard and mouse macro app for Fedora
(Wayland and X11) using Linux evdev and uinput, featuring sequential or
simultaneous playback, randomized inter-key delays, realistic key/mouse
hold durations, and optional micro mouse movement.

%prep
%autosetup -n keymacro-fedora-%{version}

%build
# Pure Python package; nothing to compile.

%install
install -d %{buildroot}%{python3_sitelib}/keymacro
install -m 0644 keymacro/*.py %{buildroot}%{python3_sitelib}/keymacro/

install -d %{buildroot}%{_bindir}
cat > %{buildroot}%{_bindir}/keymacro <<'EOF'
#!/usr/bin/python3
import sys
from keymacro.app import KeyMacroApp

if __name__ == "__main__":
    raise SystemExit(KeyMacroApp().run(sys.argv))
EOF
chmod 0755 %{buildroot}%{_bindir}/keymacro

install -Dm 0644 data/io.github.tuberken.KeyMacro.desktop \
    %{buildroot}%{_datadir}/applications/io.github.tuberken.KeyMacro.desktop
install -Dm 0644 data/io.github.tuberken.KeyMacro.svg \
    %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/io.github.tuberken.KeyMacro.svg
install -Dm 0644 data/69-keymacro.rules \
    %{buildroot}%{_udevrulesdir}/69-keymacro.rules
install -Dm 0644 data/uinput.conf \
    %{buildroot}%{_modulesloaddir}/keymacro-uinput.conf

%if %{with check}
%check
python3 -m unittest discover -s tests -v
%endif

%post
modprobe uinput >/dev/null 2>&1 || :
udevadm control --reload-rules >/dev/null 2>&1 || :
udevadm trigger --subsystem-match=input --subsystem-match=misc >/dev/null 2>&1 || :

%files
%license LICENSE
%doc README.md
%{_bindir}/keymacro
%{python3_sitelib}/keymacro/
%{_datadir}/applications/io.github.tuberken.KeyMacro.desktop
%{_datadir}/icons/hicolor/scalable/apps/io.github.tuberken.KeyMacro.svg
%{_udevrulesdir}/69-keymacro.rules
%{_modulesloaddir}/keymacro-uinput.conf

%changelog
* Sat Dec 05 2026 tuberken <tuberken@users.noreply.github.com> - 0.1.0-1
- Initial Fedora RPM package
