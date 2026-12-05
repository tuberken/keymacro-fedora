"""Unit tests for KeyMacro core modules (no display or /dev/uinput required)."""

from __future__ import annotations

import random
from pathlib import Path
import tempfile
import unittest

from evdev import ecodes

from keymacro.config import MacroConfig, load_config, save_config
from keymacro.engine import execute_combo
from keymacro.keys import (
    GDK_EVDEV_OFFSET,
    all_keyboard_ecodes,
    format_combo,
    gdk_button_to_evdev,
    gdk_keycode_to_evdev,
    keycode_to_label,
)


class FakeUInput:
    """Records EV_KEY events, EV_REL micro-mouse events, and syn() calls."""

    def __init__(self) -> None:
        self.events: list[tuple[str, int, int] | tuple[str]] = []
        self.rel_events: list[tuple[int, int]] = []

    def write(self, ev_type: int, code: int, value: int) -> None:
        if ev_type == ecodes.EV_REL:
            self.rel_events.append((code, value))
        else:
            self.events.append(("write", code, value))

    def syn(self) -> None:
        self.events.append(("syn",))


class TestKeys(unittest.TestCase):
    def test_all_keyboard_ecodes_valid_range(self) -> None:
        codes = all_keyboard_ecodes()
        self.assertIn(ecodes.KEY_A, codes)
        self.assertIn(ecodes.KEY_KP1, codes)
        self.assertNotIn(0, codes)
        self.assertNotIn(ecodes.KEY_MAX, codes)
        self.assertNotIn(ecodes.KEY_CNT, codes)

    def test_gdk_keycode_to_evdev(self) -> None:
        self.assertEqual(
            gdk_keycode_to_evdev(ecodes.KEY_A + GDK_EVDEV_OFFSET), ecodes.KEY_A
        )
        self.assertIsNone(gdk_keycode_to_evdev(0))
        self.assertIsNone(gdk_keycode_to_evdev(999999))

    def test_gdk_button_to_evdev(self) -> None:
        self.assertEqual(gdk_button_to_evdev(1), ecodes.BTN_LEFT)
        self.assertEqual(gdk_button_to_evdev(3), ecodes.BTN_RIGHT)
        self.assertEqual(gdk_button_to_evdev(2), ecodes.BTN_MIDDLE)
        self.assertIsNone(gdk_button_to_evdev(99))

    def test_keycode_to_label_and_format_combo(self) -> None:
        self.assertEqual(keycode_to_label(ecodes.KEY_LEFTCTRL), "L-Ctrl")
        self.assertEqual(keycode_to_label(ecodes.KEY_A), "A")
        self.assertEqual(keycode_to_label(ecodes.KEY_KP1), "Num 1")
        self.assertEqual(keycode_to_label(ecodes.KEY_KP4), "Num 4")
        self.assertEqual(keycode_to_label(ecodes.BTN_LEFT), "LMB")
        self.assertEqual(keycode_to_label(ecodes.BTN_RIGHT), "RMB")
        self.assertEqual(format_combo([]), "Not set")
        self.assertEqual(
            format_combo([ecodes.KEY_LEFTCTRL, ecodes.KEY_V]), "L-Ctrl + V"
        )
        self.assertEqual(
            format_combo(
                [ecodes.KEY_KP1, ecodes.KEY_KP4, ecodes.BTN_RIGHT],
                sequential=True,
            ),
            "Num 1 \u2192 Num 4 \u2192 RMB",
        )


class TestConfig(unittest.TestCase):
    def test_save_and_load_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "nested" / "config.json"
            cfg = MacroConfig(
                trigger_keys=[ecodes.KEY_LEFTCTRL, ecodes.KEY_SPACE],
                execute_keys=[ecodes.KEY_KP1, ecodes.KEY_KP4, ecodes.BTN_RIGHT],
                execution_mode="simultaneous",
                random_delay_enabled=True,
                min_delay_ms=15,
                max_delay_ms=95,
                micro_mouse_enabled=True,
                micro_mouse_px=3,
            )
            save_config(cfg, path=path)
            loaded = load_config(path=path)
            self.assertEqual(loaded, cfg)

    def test_load_missing_or_corrupt_returns_defaults(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            missing = Path(tmpdir) / "does_not_exist.json"
            self.assertEqual(load_config(missing), MacroConfig())
            self.assertEqual(load_config(missing).execution_mode, "sequential")
            self.assertFalse(load_config(missing).micro_mouse_enabled)
            self.assertEqual(load_config(missing).micro_mouse_px, 2)

            corrupt = Path(tmpdir) / "corrupt.json"
            corrupt.write_text("{not valid json", encoding="utf-8")
            self.assertEqual(load_config(corrupt), MacroConfig())


class TestExecuteCombo(unittest.TestCase):
    def test_sequential_tap_with_mouse_and_random_delays(self) -> None:
        kbd = FakeUInput()
        mouse = FakeUInput()
        sleeps: list[float] = []
        py_rng = random.Random(42)
        keys = [ecodes.KEY_KP1, ecodes.KEY_KP4, ecodes.BTN_RIGHT]

        delays = execute_combo(
            kbd,  # type: ignore[arg-type]
            keys,
            random_delay_enabled=True,
            min_delay_ms=25,
            max_delay_ms=75,
            sleep_fn=sleeps.append,
            rng=py_rng.uniform,
            sequential=True,
            mouse_uinput=mouse,  # type: ignore[arg-type]
        )

        # 2 inter-step random delays between 3 steps
        self.assertEqual(len(delays), 2)
        self.assertTrue(all(25 <= d <= 75 for d in delays))
        self.assertGreater(len(set(delays)), 1)
        # 3 tap holds + 2 inter-step delays = 5 sleeps; holds match realistic key/mouse durations
        self.assertEqual(len(sleeps), 5)
        hold_sleeps_ms = [sleeps[0] * 1000, sleeps[2] * 1000, sleeps[4] * 1000]
        self.assertTrue(50.0 <= hold_sleeps_ms[0] <= 105.0)
        self.assertTrue(50.0 <= hold_sleeps_ms[1] <= 105.0)
        self.assertTrue(55.0 <= hold_sleeps_ms[2] <= 115.0)
        self.assertGreater(len(set(hold_sleeps_ms)), 1)

        self.assertEqual(
            kbd.events,
            [
                ("write", ecodes.KEY_KP1, 1),
                ("syn",),
                ("write", ecodes.KEY_KP1, 0),
                ("syn",),
                ("write", ecodes.KEY_KP4, 1),
                ("syn",),
                ("write", ecodes.KEY_KP4, 0),
                ("syn",),
            ],
        )
        self.assertEqual(
            mouse.events,
            [
                ("write", ecodes.BTN_RIGHT, 1),
                ("syn",),
                ("write", ecodes.BTN_RIGHT, 0),
                ("syn",),
            ],
        )

    def test_sequential_micro_mouse_emits_rel_events(self) -> None:
        kbd = FakeUInput()
        mouse = FakeUInput()
        sleeps: list[float] = []
        py_rng = random.Random(123)
        keys = [ecodes.KEY_KP1, ecodes.KEY_KP4, ecodes.BTN_RIGHT]

        execute_combo(
            kbd,  # type: ignore[arg-type]
            keys,
            random_delay_enabled=True,
            min_delay_ms=30,
            max_delay_ms=70,
            sleep_fn=sleeps.append,
            rng=py_rng.uniform,
            sequential=True,
            mouse_uinput=mouse,  # type: ignore[arg-type]
            micro_mouse_enabled=True,
            micro_mouse_px=3,
            randint_fn=py_rng.randint,
        )

        # Should emit at least one EV_REL event per inter-step pause (2 pauses)
        self.assertGreaterEqual(len(mouse.rel_events), 2)
        for axis, delta in mouse.rel_events:
            self.assertIn(axis, (ecodes.REL_X, ecodes.REL_Y))
            self.assertNotEqual(delta, 0)
            self.assertTrue(-3 <= delta <= 3)

    def test_simultaneous_press_order_and_reverse_release_with_syn(self) -> None:
        fake = FakeUInput()
        sleeps: list[float] = []
        keys = [ecodes.KEY_LEFTCTRL, ecodes.KEY_LEFTSHIFT, ecodes.KEY_V]

        delays = execute_combo(
            fake,  # type: ignore[arg-type]
            keys,
            random_delay_enabled=False,
            min_delay_ms=20,
            max_delay_ms=80,
            sleep_fn=sleeps.append,
            sequential=False,
        )

        self.assertEqual(delays, [])
        self.assertEqual(
            fake.events,
            [
                ("write", ecodes.KEY_LEFTCTRL, 1),
                ("syn",),
                ("write", ecodes.KEY_LEFTSHIFT, 1),
                ("syn",),
                ("write", ecodes.KEY_V, 1),
                ("syn",),
                ("write", ecodes.KEY_V, 0),
                ("syn",),
                ("write", ecodes.KEY_LEFTSHIFT, 0),
                ("syn",),
                ("write", ecodes.KEY_LEFTCTRL, 0),
                ("syn",),
            ],
        )
        # 2 inter-press + 1 hold + 2 inter-release = 5 sleeps
        self.assertEqual(len(sleeps), 5)

    def test_simultaneous_random_delay_bounds_and_variation(self) -> None:
        fake = FakeUInput()
        sleeps: list[float] = []
        rng = random.Random(42).uniform
        keys = [ecodes.KEY_LEFTCTRL, ecodes.KEY_C]

        delays = execute_combo(
            fake,  # type: ignore[arg-type]
            keys,
            random_delay_enabled=True,
            min_delay_ms=25,
            max_delay_ms=75,
            sleep_fn=sleeps.append,
            rng=rng,
            sequential=False,
        )

        # 1 inter-press + 1 hold + 1 inter-release = 3 delays
        self.assertEqual(len(delays), 3)
        self.assertTrue(all(25 <= d <= 75 for d in delays))
        self.assertGreater(len(set(delays)), 1)
        self.assertEqual(len(sleeps), 3)

    def test_reversed_bounds_handled_safely(self) -> None:
        fake = FakeUInput()
        sleeps: list[float] = []
        delays = execute_combo(
            fake,  # type: ignore[arg-type]
            [ecodes.KEY_A, ecodes.KEY_B],
            random_delay_enabled=True,
            min_delay_ms=90,
            max_delay_ms=30,
            sleep_fn=sleeps.append,
            rng=random.Random(7).uniform,
            sequential=False,
        )
        self.assertTrue(all(30 <= d <= 90 for d in delays))

    def test_single_key_simultaneous_applies_hold_delay(self) -> None:
        fake = FakeUInput()
        sleeps: list[float] = []
        delays = execute_combo(
            fake,  # type: ignore[arg-type]
            [ecodes.KEY_F5],
            random_delay_enabled=True,
            min_delay_ms=40,
            max_delay_ms=60,
            sleep_fn=sleeps.append,
            rng=random.Random(1).uniform,
            sequential=False,
        )
        self.assertEqual(len(delays), 1)
        self.assertTrue(40 <= delays[0] <= 60)
        self.assertEqual(
            fake.events,
            [
                ("write", ecodes.KEY_F5, 1),
                ("syn",),
                ("write", ecodes.KEY_F5, 0),
                ("syn",),
            ],
        )


if __name__ == "__main__":
    unittest.main()
