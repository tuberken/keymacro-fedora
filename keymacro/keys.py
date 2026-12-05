"""Keycode conversion and human-readable formatting built on evdev.ecodes."""

from __future__ import annotations

from evdev import ecodes

GDK_EVDEV_OFFSET = 8

MOUSE_BUTTON_ECODES: list[int] = [
    ecodes.BTN_LEFT,
    ecodes.BTN_RIGHT,
    ecodes.BTN_MIDDLE,
    ecodes.BTN_SIDE,
    ecodes.BTN_EXTRA,
]

GDK_BUTTON_TO_EVDEV: dict[int, int] = {
    1: ecodes.BTN_LEFT,
    2: ecodes.BTN_MIDDLE,
    3: ecodes.BTN_RIGHT,
    8: ecodes.BTN_SIDE,
    9: ecodes.BTN_EXTRA,
}

_FRIENDLY_NAMES: dict[int, str] = {
    ecodes.KEY_LEFTCTRL: "L-Ctrl",
    ecodes.KEY_RIGHTCTRL: "R-Ctrl",
    ecodes.KEY_LEFTSHIFT: "L-Shift",
    ecodes.KEY_RIGHTSHIFT: "R-Shift",
    ecodes.KEY_LEFTALT: "L-Alt",
    ecodes.KEY_RIGHTALT: "R-Alt",
    ecodes.KEY_LEFTMETA: "Super",
    ecodes.KEY_RIGHTMETA: "R-Super",
    ecodes.KEY_SPACE: "Space",
    ecodes.KEY_ENTER: "Enter",
    ecodes.KEY_KPENTER: "KP-Enter",
    ecodes.KEY_BACKSPACE: "Backspace",
    ecodes.KEY_TAB: "Tab",
    ecodes.KEY_ESC: "Esc",
    ecodes.KEY_CAPSLOCK: "CapsLock",
    ecodes.KEY_DELETE: "Del",
    ecodes.KEY_INSERT: "Ins",
    ecodes.KEY_HOME: "Home",
    ecodes.KEY_END: "End",
    ecodes.KEY_PAGEUP: "PgUp",
    ecodes.KEY_PAGEDOWN: "PgDn",
    ecodes.KEY_UP: "Up",
    ecodes.KEY_DOWN: "Down",
    ecodes.KEY_LEFT: "Left",
    ecodes.KEY_RIGHT: "Right",
    ecodes.KEY_GRAVE: "`",
    ecodes.KEY_MINUS: "-",
    ecodes.KEY_EQUAL: "=",
    ecodes.KEY_LEFTBRACE: "[",
    ecodes.KEY_RIGHTBRACE: "]",
    ecodes.KEY_BACKSLASH: "\\",
    ecodes.KEY_SEMICOLON: ";",
    ecodes.KEY_APOSTROPHE: "'",
    ecodes.KEY_COMMA: ",",
    ecodes.KEY_DOT: ".",
    ecodes.KEY_SLASH: "/",
    ecodes.KEY_KP0: "Num 0",
    ecodes.KEY_KP1: "Num 1",
    ecodes.KEY_KP2: "Num 2",
    ecodes.KEY_KP3: "Num 3",
    ecodes.KEY_KP4: "Num 4",
    ecodes.KEY_KP5: "Num 5",
    ecodes.KEY_KP6: "Num 6",
    ecodes.KEY_KP7: "Num 7",
    ecodes.KEY_KP8: "Num 8",
    ecodes.KEY_KP9: "Num 9",
    ecodes.KEY_KPPLUS: "Num +",
    ecodes.KEY_KPMINUS: "Num -",
    ecodes.KEY_KPASTERISK: "Num *",
    ecodes.KEY_KPSLASH: "Num /",
    ecodes.KEY_KPDOT: "Num .",
    ecodes.BTN_LEFT: "LMB",
    ecodes.BTN_RIGHT: "RMB",
    ecodes.BTN_MIDDLE: "MMB",
    ecodes.BTN_SIDE: "Mouse4",
    ecodes.BTN_EXTRA: "Mouse5",
}


def all_keyboard_ecodes() -> list[int]:
    """Return sorted valid integer evdev keycodes (excluding KEY_RESERVED/KEY_MAX/KEY_CNT)."""
    return sorted(
        k for k in ecodes.KEY.keys() if isinstance(k, int) and 0 < k < ecodes.KEY_MAX
    )


def is_mouse_button(code: int) -> bool:
    """Return True if the evdev code is a supported mouse button."""
    return code in MOUSE_BUTTON_ECODES


def gdk_keycode_to_evdev(hardware_keycode: int) -> int | None:
    """Convert a GDK hardware_keycode (Wayland/X11 XKB) to an evdev KEY_* code."""
    code = hardware_keycode - GDK_EVDEV_OFFSET
    if code < 0 or code not in ecodes.KEY:
        return None
    return code


def gdk_button_to_evdev(button: int) -> int | None:
    """Convert a GDK mouse button number to an evdev BTN_* code."""
    return GDK_BUTTON_TO_EVDEV.get(button)


def keycode_to_label(code: int) -> str:
    """Return a clean human-readable label for an evdev KEY_* or BTN_* code."""
    if code in _FRIENDLY_NAMES:
        return _FRIENDLY_NAMES[code]

    raw = ecodes.KEY.get(code)
    if raw is None:
        raw = ecodes.BTN.get(code)
    if raw is None:
        return f"Key({code})"

    if isinstance(raw, (list, tuple)):
        raw = raw[0]

    name = str(raw)
    if name.startswith("KEY_"):
        name = name[4:]
    elif name.startswith("BTN_"):
        name = name[4:]

    if len(name) == 1:
        return name.upper()
    if name.startswith("F") and name[1:].isdigit():
        return name
    return name.replace("_", " ").title()


def format_combo(codes: list[int], sequential: bool = False) -> str:
    """Format a list of evdev codes as 'K1 → K2' (sequential) or 'K1 + K2' (chord)."""
    if not codes:
        return "Not set"
    sep = " \u2192 " if sequential else " + "
    return sep.join(keycode_to_label(c) for c in codes)
