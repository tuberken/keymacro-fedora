"""Global evdev hotkey listener and uinput macro executor."""

from __future__ import annotations

from dataclasses import dataclass
import os
import random
import selectors
import threading
import time
from typing import Callable

import evdev
from evdev import ecodes

from keymacro.config import MacroConfig
from keymacro.keys import (
    MOUSE_BUTTON_ECODES,
    all_keyboard_ecodes,
    format_combo,
    is_mouse_button,
)

VIRTUAL_KEYBOARD_NAME = "KeyMacro Virtual Keyboard"
VIRTUAL_MOUSE_NAME = "KeyMacro Virtual Mouse"
VIRTUAL_DEVICE_NAMES = {VIRTUAL_KEYBOARD_NAME, VIRTUAL_MOUSE_NAME}
_PROBE_KEYS = {ecodes.KEY_A, ecodes.KEY_ENTER, ecodes.KEY_SPACE}
_PROBE_MOUSE = set(MOUSE_BUTTON_ECODES)

KEY_HOLD_MIN_MS = 50
KEY_HOLD_MAX_MS = 105
MOUSE_HOLD_MIN_MS = 55
MOUSE_HOLD_MAX_MS = 115


@dataclass
class PermissionStatus:
    """Diagnostic status for /dev/input and /dev/uinput access."""

    can_read_input: bool
    can_write_uinput: bool
    keyboard_count: int
    message: str


def _is_physical_input_device(dev: evdev.InputDevice) -> bool:
    if dev.name in VIRTUAL_DEVICE_NAMES:
        return False
    caps = dev.capabilities(verbose=False)
    key_caps = caps.get(ecodes.EV_KEY)
    if not key_caps:
        return False
    return bool(_PROBE_KEYS.intersection(key_caps) or _PROBE_MOUSE.intersection(key_caps))


def find_input_devices() -> list[evdev.InputDevice]:
    """Open and return physical keyboard and mouse InputDevice instances."""
    devices: list[evdev.InputDevice] = []
    for path in evdev.list_devices():
        try:
            dev = evdev.InputDevice(path)
        except OSError:
            continue
        if _is_physical_input_device(dev):
            devices.append(dev)
        else:
            dev.close()
    return devices


def check_permissions() -> PermissionStatus:
    """Check whether /dev/input/event* and /dev/uinput are accessible."""
    can_write_uinput = os.path.exists("/dev/uinput") and os.access(
        "/dev/uinput", os.R_OK | os.W_OK
    )
    devices = find_input_devices()
    device_count = len(devices)
    for dev in devices:
        dev.close()

    can_read_input = device_count > 0
    if can_read_input and can_write_uinput:
        return PermissionStatus(
            can_read_input=True,
            can_write_uinput=True,
            keyboard_count=device_count,
            message=f"Ready ({device_count} input device(s) detected)",
        )

    missing: list[str] = []
    if not can_read_input:
        missing.append("no readable input devices in /dev/input/event*")
    if not can_write_uinput:
        missing.append("/dev/uinput is not writable")
    return PermissionStatus(
        can_read_input=can_read_input,
        can_write_uinput=can_write_uinput,
        keyboard_count=device_count,
        message="Missing permissions: " + "; ".join(missing),
    )


def _emit_micro_mouse(
    mouse_uinput: evdev.UInput,
    max_px: int,
    randint_fn: Callable[[int, int], int],
) -> None:
    dx = randint_fn(-max_px, max_px)
    dy = randint_fn(-max_px, max_px)
    if dx == 0 and dy == 0:
        dx = 1 if randint_fn(0, 1) else -1
    if dx != 0:
        mouse_uinput.write(ecodes.EV_REL, ecodes.REL_X, dx)
    if dy != 0:
        mouse_uinput.write(ecodes.EV_REL, ecodes.REL_Y, dy)
    mouse_uinput.syn()


def execute_combo(
    uinput: evdev.UInput,
    keys: list[int],
    random_delay_enabled: bool,
    min_delay_ms: int,
    max_delay_ms: int,
    sleep_fn: Callable[[float], None] = time.sleep,
    rng: Callable[[float, float], float] = random.uniform,
    sequential: bool = True,
    mouse_uinput: evdev.UInput | None = None,
    micro_mouse_enabled: bool = False,
    micro_mouse_px: int = 2,
    randint_fn: Callable[[int, int], int] = random.randint,
) -> list[int]:
    """Execute keys either sequentially (tap each in order) or simultaneously (chord)."""
    if not keys:
        return []

    lo = min(min_delay_ms, max_delay_ms)
    hi = max(min_delay_ms, max_delay_ms)
    delays_ms: list[int] = []

    def target_for(code: int) -> evdev.UInput:
        if mouse_uinput is not None and is_mouse_button(code):
            return mouse_uinput
        return uinput

    def pause(fixed_s: float = 0.005) -> None:
        if random_delay_enabled:
            ms = rng(lo, hi)
            delays_ms.append(round(ms))
            total_s = max(0.0, ms / 1000.0)
        else:
            total_s = fixed_s

        if micro_mouse_enabled and mouse_uinput is not None and micro_mouse_px >= 1:
            frac = max(0.0, min(1.0, rng(0.25, 0.75)))
            if total_s > 0:
                sleep_fn(total_s * frac)
            _emit_micro_mouse(mouse_uinput, max(1, micro_mouse_px), randint_fn)
            if total_s > 0:
                sleep_fn(total_s * (1.0 - frac))
        elif total_s > 0:
            sleep_fn(total_s)

    if sequential:
        for idx, code in enumerate(keys):
            if idx > 0:
                pause(0.010)
            target = target_for(code)
            target.write(ecodes.EV_KEY, code, 1)
            target.syn()
            is_mouse = is_mouse_button(code)
            if random_delay_enabled:
                h_lo, h_hi = (
                    (MOUSE_HOLD_MIN_MS, MOUSE_HOLD_MAX_MS)
                    if is_mouse
                    else (KEY_HOLD_MIN_MS, KEY_HOLD_MAX_MS)
                )
                hold_s = ((rng(h_lo, h_hi) + rng(h_lo, h_hi)) / 2.0) / 1000.0
            else:
                hold_s = 0.075 if is_mouse else 0.070
            sleep_fn(hold_s)
            target.write(ecodes.EV_KEY, code, 0)
            target.syn()
        return delays_ms

    for idx, code in enumerate(keys):
        if idx > 0:
            pause(0.005)
        target = target_for(code)
        target.write(ecodes.EV_KEY, code, 1)
        target.syn()

    pause(0.015)

    for idx, code in enumerate(reversed(keys)):
        if idx > 0:
            pause(0.005)
        target = target_for(code)
        target.write(ecodes.EV_KEY, code, 0)
        target.syn()

    return delays_ms


class MacroEngine:
    """Background evdev listener that triggers uinput macro execution."""

    def __init__(
        self,
        config: MacroConfig,
        on_status: Callable[[str], None] | None = None,
    ) -> None:
        self.config = config
        self.on_status = on_status
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._devices: list[evdev.InputDevice] = []
        self._kbd_uinput: evdev.UInput | None = None
        self._mouse_uinput: evdev.UInput | None = None

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def _emit_status(self, text: str) -> None:
        if self.on_status is not None:
            self.on_status(text)

    def start(self) -> tuple[bool, str]:
        """Validate config, open devices + UInputs, and start listener thread."""
        if self.running:
            return True, "Already listening"

        if not self.config.trigger_keys:
            return False, "Set a Trigger combination first."
        if not self.config.execute_keys:
            return False, "Set an Execute combination first."

        devices = find_input_devices()
        if not devices:
            return False, "Cannot read input devices. Run ./setup-permissions.sh."

        kbd_uinput: evdev.UInput | None = None
        mouse_uinput: evdev.UInput | None = None
        try:
            kbd_uinput = evdev.UInput(
                events={ecodes.EV_KEY: all_keyboard_ecodes()},
                name=VIRTUAL_KEYBOARD_NAME,
            )
            mouse_uinput = evdev.UInput(
                events={
                    ecodes.EV_KEY: MOUSE_BUTTON_ECODES,
                    ecodes.EV_REL: [ecodes.REL_X, ecodes.REL_Y],
                },
                name=VIRTUAL_MOUSE_NAME,
            )
        except OSError as exc:
            for dev in devices:
                dev.close()
            if kbd_uinput is not None:
                kbd_uinput.close()
            if mouse_uinput is not None:
                mouse_uinput.close()
            return False, f"Cannot open /dev/uinput ({exc}). Run ./setup-permissions.sh."

        self._devices = devices
        self._kbd_uinput = kbd_uinput
        self._mouse_uinput = mouse_uinput
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._listen_loop, name="keymacro-listener", daemon=True
        )
        self._thread.start()
        return True, f"Listening on {len(devices)} input device(s)..."

    def stop(self) -> None:
        """Stop listener thread and close all devices."""
        self._stop_event.set()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=1.0)
        self._thread = None

        for dev in self._devices:
            try:
                dev.close()
            except OSError:
                pass
        self._devices = []

        for ui in (self._kbd_uinput, self._mouse_uinput):
            if ui is not None:
                try:
                    ui.close()
                except OSError:
                    pass
        self._kbd_uinput = None
        self._mouse_uinput = None

    def _listen_loop(self) -> None:
        selector = selectors.DefaultSelector()
        for dev in self._devices:
            try:
                selector.register(dev, selectors.EVENT_READ)
            except (OSError, ValueError):
                pass

        trigger_set = set(self.config.trigger_keys)
        pressed: set[int] = set()
        trigger_armed = True
        waiting_release = False
        release_deadline = 0.0

        try:
            while not self._stop_event.is_set() and selector.get_map():
                events = selector.select(timeout=0.1)
                for key, _ in events:
                    dev = key.fileobj
                    try:
                        for ev in dev.read():
                            if ev.type != ecodes.EV_KEY:
                                continue
                            if ev.value == 1:
                                pressed.add(ev.code)
                            elif ev.value == 0:
                                pressed.discard(ev.code)
                    except OSError:
                        try:
                            selector.unregister(dev)
                        except KeyError:
                            pass

                if waiting_release:
                    if not trigger_set.intersection(pressed) or time.monotonic() >= release_deadline:
                        waiting_release = False
                        self._run_macro()
                        trigger_armed = not trigger_set.issubset(pressed)
                    continue

                if trigger_set.issubset(pressed):
                    if trigger_armed:
                        waiting_release = True
                        release_deadline = time.monotonic() + 1.0
                else:
                    trigger_armed = True
        finally:
            selector.close()

    def _run_macro(self) -> None:
        if self._kbd_uinput is None or self._stop_event.is_set():
            return
        sequential = self.config.execution_mode == "sequential"
        delays = execute_combo(
            self._kbd_uinput,
            self.config.execute_keys,
            self.config.random_delay_enabled,
            self.config.min_delay_ms,
            self.config.max_delay_ms,
            sequential=sequential,
            mouse_uinput=self._mouse_uinput,
            micro_mouse_enabled=self.config.micro_mouse_enabled,
            micro_mouse_px=self.config.micro_mouse_px,
        )
        combo_label = format_combo(self.config.execute_keys, sequential=sequential)
        if delays:
            delay_str = ", ".join(f"{d}ms" for d in delays)
            self._emit_status(f"Executed {combo_label} (delays: {delay_str})")
        else:
            self._emit_status(f"Executed {combo_label}")
