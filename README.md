# KeyMacro for Fedora

A lightweight GTK4 + Libadwaita keyboard & mouse macro app built for Fedora Workstation (Wayland and X11) using Linux `evdev` and `uinput`.

> [!NOTE]
> **Disclaimer:** I am not a software developer. This project was created with the help of an LLM for personal use and is shared as-is.

## Features

- **Pick Trigger Combination**: Click **Pick…** next to *Trigger Combination* and press any key/mouse combo.
- **Pick Execute Combination**: Click **Pick…** next to *Execute Combination* to record a sequence (e.g. `Num 1 → Num 4 → RMB`) and click **Done** when finished.
- **Sequential or Simultaneous Mode**:
  - **Sequential (tap in order)**: Taps each key/mouse button one by one with a natural varying hold duration (`50–105 ms` for keys, `55–115 ms` for mouse buttons) and a randomized millisecond delay between steps, ignoring how fast or slow you pressed them while recording.
  - **Simultaneous (hold together)**: Presses all keys in order, holds, and releases in reverse order.
- **Mouse Button Support**: Supports `LMB`, `RMB`, `MMB`, `Mouse4`, and `Mouse5` alongside keyboard keys.
- **Micro Mouse Movement**: Optional **Micro Mouse Movement** toggle adds tiny random cursor nudges (`1–10 px`) in between key/button presses.
- **Wayland-Native**: Uses kernel `evdev` to listen globally and `uinput` to emit virtual keystrokes and mouse events, so it works on GNOME Wayland without X11 workarounds.

## Install / Build Fedora RPM

Build and install the RPM locally (automatically installs the app, icon, desktop entry, `69-keymacro.rules` udev `uaccess` rule, and `uinput` module config):

```bash
./build-rpm.sh
sudo dnf install ./rpmbuild/RPMS/noarch/keymacro-*.rpm
```

## Running from Source

Fedora 44 Workstation includes Python 3, GTK4, Libadwaita, and `python3-evdev`. If any package is missing on another Fedora spin:

```bash
sudo dnf install python3-gobject gtk4 libadwaita python3-evdev
```

Grant immediate `uaccess` permissions for `/dev/input/event*` and `/dev/uinput` (no logout or `sg` needed):

```bash
./setup-permissions.sh
```

Optionally add to your user app menu:

```bash
./install-desktop.sh
```

Launch **KeyMacro** from the Fedora app menu or run:

```bash
./main.py
```

Settings are saved automatically to `~/.config/keymacro-fedora/config.json`.
