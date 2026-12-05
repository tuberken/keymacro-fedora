"""GTK4 + Libadwaita GUI for KeyMacro."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Adw, GLib, GObject, Gtk  # noqa: E402

from keymacro import APP_ID, APP_NAME  # noqa: E402
from keymacro.config import MacroConfig, load_config, save_config  # noqa: E402
from keymacro.engine import MacroEngine, check_permissions  # noqa: E402
from keymacro.keys import (  # noqa: E402
    format_combo,
    gdk_button_to_evdev,
    gdk_keycode_to_evdev,
)


class KeyMacroWindow(Adw.ApplicationWindow):
    """Main application window for configuring and running KeyMacro."""

    def __init__(self, app: Adw.Application) -> None:
        super().__init__(application=app, title=APP_NAME)
        self.set_default_size(480, 620)
        self.set_resizable(True)

        self.cfg: MacroConfig = load_config()
        self.engine = MacroEngine(self.cfg, on_status=self._on_engine_status)

        self._active_picker: str | None = None
        self._pressed_now: set[int] = set()
        self._recorded: list[int] = []
        self._updating_programmatically = False

        self._build_ui()
        self._attach_input_controllers()
        self._refresh_permission_banner()
        self._sync_ui_from_config()

        self.connect("close-request", self._on_close_request)

    def _build_ui(self) -> None:
        toolbar_view = Adw.ToolbarView()
        header = Adw.HeaderBar()
        toolbar_view.add_top_bar(header)

        self.banner = Adw.Banner(
            title="Input permissions needed — run ./setup-permissions.sh",
            button_label="Recheck",
        )
        self.banner.connect("button-clicked", lambda *_: self._refresh_permission_banner())
        toolbar_view.add_top_bar(self.banner)

        content_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=20)
        content_box.set_margin_top(20)
        content_box.set_margin_bottom(24)
        content_box.set_margin_start(16)
        content_box.set_margin_end(16)

        # --- Key Combinations ---
        combo_group = Adw.PreferencesGroup(
            title="Key Combinations",
            description="Pick a trigger shortcut and the sequence or chord to execute.",
        )

        self.trigger_row, self.trigger_pick_btn, trigger_clear_btn = self._make_combo_row(
            "Trigger Combination", "trigger"
        )
        trigger_clear_btn.connect("clicked", lambda *_: self._clear_combo("trigger"))
        combo_group.add(self.trigger_row)

        self.execute_row, self.execute_pick_btn, execute_clear_btn = self._make_combo_row(
            "Execute Combination", "execute"
        )
        execute_clear_btn.connect("clicked", lambda *_: self._clear_combo("execute"))
        combo_group.add(self.execute_row)

        self.mode_row = Adw.ComboRow(
            title="Execution Mode",
            subtitle="Sequential taps each key/button in order with random delays",
        )
        self.mode_row.set_model(
            Gtk.StringList.new(["Sequential (tap in order)", "Simultaneous (hold together)"])
        )
        self.mode_row.connect("notify::selected", self._on_mode_changed)
        combo_group.add(self.mode_row)

        content_box.append(combo_group)

        # --- Random Delay & Humanization ---
        delay_group = Adw.PreferencesGroup(title="Random Delay and Humanization")

        self.delay_switch = Adw.SwitchRow(
            title="Random Delay Between Keys",
            subtitle="Varying millisecond pause between each key event",
        )
        self.delay_switch.connect("notify::active", self._on_delay_setting_changed)
        delay_group.add(self.delay_switch)

        self.min_spin = Adw.SpinRow.new_with_range(0, 5000, 5)
        self.min_spin.set_title("Minimum Delay (ms)")
        self.min_spin.connect("notify::value", self._on_min_changed)
        delay_group.add(self.min_spin)

        self.max_spin = Adw.SpinRow.new_with_range(0, 5000, 5)
        self.max_spin.set_title("Maximum Delay (ms)")
        self.max_spin.connect("notify::value", self._on_max_changed)
        delay_group.add(self.max_spin)

        self.delay_switch.bind_property(
            "active", self.min_spin, "sensitive", GObject.BindingFlags.SYNC_CREATE
        )
        self.delay_switch.bind_property(
            "active", self.max_spin, "sensitive", GObject.BindingFlags.SYNC_CREATE
        )

        self.micro_mouse_switch = Adw.SwitchRow(
            title="Micro Mouse Movement",
            subtitle="Add tiny random cursor nudges between key presses",
        )
        self.micro_mouse_switch.connect("notify::active", self._on_micro_mouse_toggled)
        delay_group.add(self.micro_mouse_switch)

        self.micro_mouse_spin = Adw.SpinRow.new_with_range(1, 10, 1)
        self.micro_mouse_spin.set_title("Max Mouse Jitter (px)")
        self.micro_mouse_spin.connect("notify::value", self._on_micro_mouse_px_changed)
        delay_group.add(self.micro_mouse_spin)

        self.micro_mouse_switch.bind_property(
            "active",
            self.micro_mouse_spin,
            "sensitive",
            GObject.BindingFlags.SYNC_CREATE,
        )

        content_box.append(delay_group)

        # --- Control ---
        control_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        control_box.set_halign(Gtk.Align.CENTER)
        control_box.set_margin_top(4)

        self.listen_btn = Gtk.ToggleButton(label="Start Listening")
        self.listen_btn.add_css_class("suggested-action")
        self.listen_btn.add_css_class("pill")
        self.listen_btn.set_size_request(220, 44)
        self.listen_btn.connect("toggled", self._on_listen_toggled)
        control_box.append(self.listen_btn)

        self.status_label = Gtk.Label(label="Idle")
        self.status_label.add_css_class("dim-label")
        self.status_label.add_css_class("caption")
        self.status_label.set_wrap(True)
        self.status_label.set_justify(Gtk.Justification.CENTER)
        control_box.append(self.status_label)

        content_box.append(control_box)

        clamp = Adw.Clamp(maximum_size=480, child=content_box)
        scrolled = Gtk.ScrolledWindow(
            hscrollbar_policy=Gtk.PolicyType.NEVER,
            vscrollbar_policy=Gtk.PolicyType.AUTOMATIC,
            propagate_natural_height=True,
            child=clamp,
        )
        toolbar_view.set_content(scrolled)
        self.set_content(toolbar_view)

    def _make_combo_row(
        self, title: str, kind: str
    ) -> tuple[Adw.ActionRow, Gtk.ToggleButton, Gtk.Button]:
        row = Adw.ActionRow(title=title, subtitle="Not set")

        pick_btn = Gtk.ToggleButton(label="Pick…")
        pick_btn.set_valign(Gtk.Align.CENTER)
        pick_btn.connect("toggled", self._on_pick_toggled, kind)

        clear_btn = Gtk.Button(icon_name="edit-clear-symbolic")
        clear_btn.set_valign(Gtk.Align.CENTER)
        clear_btn.add_css_class("flat")
        clear_btn.set_tooltip_text("Clear combination")

        row.add_suffix(pick_btn)
        row.add_suffix(clear_btn)
        return row, pick_btn, clear_btn

    def _attach_input_controllers(self) -> None:
        key_ctrl = Gtk.EventControllerKey()
        key_ctrl.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        key_ctrl.connect("key-pressed", self._on_key_pressed)
        key_ctrl.connect("key-released", self._on_key_released)
        self.add_controller(key_ctrl)

        mouse_ctrl = Gtk.GestureClick()
        mouse_ctrl.set_button(0)
        mouse_ctrl.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        mouse_ctrl.connect("pressed", self._on_mouse_pressed)
        mouse_ctrl.connect("released", self._on_mouse_released)
        self.add_controller(mouse_ctrl)

    def _is_sequential_execute_picker(self) -> bool:
        return (
            self._active_picker == "execute"
            and self.cfg.execution_mode == "sequential"
        )

    def _refresh_permission_banner(self, update_status: bool = True) -> None:
        status = check_permissions()
        needs_perms = not (status.can_read_input and status.can_write_uinput)
        self.banner.set_revealed(needs_perms)
        if update_status and not needs_perms and not self.engine.running:
            self.status_label.set_label(status.message)

    def _sync_ui_from_config(self) -> None:
        self._updating_programmatically = True
        try:
            sequential = self.cfg.execution_mode == "sequential"
            self.trigger_row.set_subtitle(format_combo(self.cfg.trigger_keys))
            self.execute_row.set_subtitle(
                format_combo(self.cfg.execute_keys, sequential=sequential)
            )
            self.mode_row.set_selected(0 if sequential else 1)
            self.delay_switch.set_active(self.cfg.random_delay_enabled)
            self.min_spin.set_value(self.cfg.min_delay_ms)
            self.max_spin.set_value(self.cfg.max_delay_ms)
            self.micro_mouse_switch.set_active(self.cfg.micro_mouse_enabled)
            self.micro_mouse_spin.set_value(self.cfg.micro_mouse_px)
        finally:
            self._updating_programmatically = False

    def _on_mode_changed(self, *_args: object) -> None:
        if self._updating_programmatically:
            return
        self._cancel_picker()
        self.cfg.execution_mode = (
            "sequential" if self.mode_row.get_selected() == 0 else "simultaneous"
        )
        save_config(self.cfg)
        self._sync_ui_from_config()

    def _on_delay_setting_changed(self, *_args: object) -> None:
        if self._updating_programmatically:
            return
        self.cfg.random_delay_enabled = self.delay_switch.get_active()
        save_config(self.cfg)

    def _on_min_changed(self, *_args: object) -> None:
        if self._updating_programmatically:
            return
        val = int(self.min_spin.get_value())
        self.cfg.min_delay_ms = val
        if val > int(self.max_spin.get_value()):
            self._updating_programmatically = True
            self.max_spin.set_value(val)
            self._updating_programmatically = False
            self.cfg.max_delay_ms = val
        save_config(self.cfg)

    def _on_max_changed(self, *_args: object) -> None:
        if self._updating_programmatically:
            return
        val = int(self.max_spin.get_value())
        self.cfg.max_delay_ms = val
        if val < int(self.min_spin.get_value()):
            self._updating_programmatically = True
            self.min_spin.set_value(val)
            self._updating_programmatically = False
            self.cfg.min_delay_ms = val
        save_config(self.cfg)

    def _on_micro_mouse_toggled(self, *_args: object) -> None:
        if self._updating_programmatically:
            return
        self.cfg.micro_mouse_enabled = self.micro_mouse_switch.get_active()
        save_config(self.cfg)

    def _on_micro_mouse_px_changed(self, *_args: object) -> None:
        if self._updating_programmatically:
            return
        self.cfg.micro_mouse_px = int(self.micro_mouse_spin.get_value())
        save_config(self.cfg)

    def _clear_combo(self, kind: str) -> None:
        self._cancel_picker()
        if kind == "trigger":
            self.cfg.trigger_keys = []
        else:
            self.cfg.execute_keys = []
        save_config(self.cfg)
        self._sync_ui_from_config()

    def _on_pick_toggled(self, btn: Gtk.ToggleButton, kind: str) -> None:
        if self._updating_programmatically:
            return

        if btn.get_active():
            if self.listen_btn.get_active():
                self.listen_btn.set_active(False)

            other = self.execute_pick_btn if kind == "trigger" else self.trigger_pick_btn
            if other.get_active():
                self._updating_programmatically = True
                other.set_active(False)
                other.set_label("Pick…")
                self._updating_programmatically = False

            self._active_picker = kind
            self._pressed_now.clear()
            self._recorded.clear()

            row = self.trigger_row if kind == "trigger" else self.execute_row
            if self._is_sequential_execute_picker():
                btn.set_label("Done")
                row.set_subtitle("Press keys/mouse buttons in order, then click Done…")
            else:
                btn.set_label("Press keys…")
                row.set_subtitle("Press your key combination now…")
        else:
            if self._is_sequential_execute_picker() and self._recorded:
                self.cfg.execute_keys = list(self._recorded)
                save_config(self.cfg)
            self._cancel_picker()

    def _cancel_picker(self) -> None:
        self._active_picker = None
        self._pressed_now.clear()
        self._recorded.clear()
        self._updating_programmatically = True
        self.trigger_pick_btn.set_active(False)
        self.trigger_pick_btn.set_label("Pick…")
        self.execute_pick_btn.set_active(False)
        self.execute_pick_btn.set_label("Pick…")
        self._updating_programmatically = False
        self._sync_ui_from_config()

    def _record_press(self, ev_code: int) -> None:
        seq_mode = self._is_sequential_execute_picker()
        if seq_mode:
            if ev_code not in self._pressed_now:
                self._recorded.append(ev_code)
            self._pressed_now.add(ev_code)
        else:
            self._pressed_now.add(ev_code)
            if ev_code not in self._recorded:
                self._recorded.append(ev_code)

        row = self.trigger_row if self._active_picker == "trigger" else self.execute_row
        row.set_subtitle(format_combo(self._recorded, sequential=seq_mode))

    def _record_release(self, ev_code: int) -> None:
        self._pressed_now.discard(ev_code)
        if self._is_sequential_execute_picker():
            return
        if not self._pressed_now and self._recorded:
            if self._active_picker == "trigger":
                self.cfg.trigger_keys = list(self._recorded)
            else:
                self.cfg.execute_keys = list(self._recorded)
            save_config(self.cfg)
            self._cancel_picker()

    def _on_key_pressed(
        self,
        _controller: Gtk.EventControllerKey,
        _keyval: int,
        keycode: int,
        _state: int,
    ) -> bool:
        if self._active_picker is None:
            return False

        ev_code = gdk_keycode_to_evdev(keycode)
        if ev_code is None:
            return True

        self._record_press(ev_code)
        return True

    def _on_key_released(
        self,
        _controller: Gtk.EventControllerKey,
        _keyval: int,
        keycode: int,
        _state: int,
    ) -> bool:
        if self._active_picker is None:
            return False

        ev_code = gdk_keycode_to_evdev(keycode)
        if ev_code is not None:
            self._record_release(ev_code)
        return True

    def _on_mouse_pressed(
        self,
        gesture: Gtk.GestureClick,
        _n_press: int,
        x: float,
        y: float,
    ) -> None:
        if self._active_picker is None:
            return

        active_btn = (
            self.trigger_pick_btn
            if self._active_picker == "trigger"
            else self.execute_pick_btn
        )
        widget = self.pick(x, y, Gtk.PickFlags.DEFAULT)
        if widget is not None and (widget is active_btn or widget.is_ancestor(active_btn)):
            return

        ev_code = gdk_button_to_evdev(gesture.get_current_button())
        if ev_code is None:
            return

        gesture.set_state(Gtk.EventSequenceState.CLAIMED)
        self._record_press(ev_code)

    def _on_mouse_released(
        self,
        gesture: Gtk.GestureClick,
        _n_press: int,
        _x: float,
        _y: float,
    ) -> None:
        if self._active_picker is None:
            return

        ev_code = gdk_button_to_evdev(gesture.get_current_button())
        if ev_code is not None and ev_code in self._pressed_now:
            self._record_release(ev_code)

    def _on_listen_toggled(self, btn: Gtk.ToggleButton) -> None:
        if self._updating_programmatically:
            return
        if btn.get_active():
            self._cancel_picker()
            ok, msg = self.engine.start()
            if not ok:
                self._updating_programmatically = True
                btn.set_active(False)
                self._updating_programmatically = False
                self._refresh_permission_banner(update_status=False)
                self.status_label.set_label(msg)
                return
            btn.set_label("Stop Listening")
            btn.remove_css_class("suggested-action")
            btn.add_css_class("destructive-action")
            self.status_label.set_label(msg)
        else:
            self.engine.stop()
            btn.set_label("Start Listening")
            btn.remove_css_class("destructive-action")
            btn.add_css_class("suggested-action")
            self.status_label.set_label("Stopped")

    def _on_engine_status(self, text: str) -> None:
        GLib.idle_add(self.status_label.set_label, text)

    def _on_close_request(self, *_args: object) -> bool:
        self.engine.stop()
        return False


class KeyMacroApp(Adw.Application):
    """Libadwaita application wrapper."""

    def __init__(self) -> None:
        super().__init__(application_id=APP_ID)

    def do_activate(self) -> None:
        win = self.get_active_window()
        if win is None:
            win = KeyMacroWindow(self)
        win.present()
