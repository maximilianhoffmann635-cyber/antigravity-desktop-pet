"""GTK3/Cairo Desktop-Overlay, System-Tray & Funktionsmenü für das Antigravity Desktop-Tierchen."""

from __future__ import annotations

import datetime
import fcntl
import math
import os
import signal
import sys
import time
from pathlib import Path

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk

from . import __app_name__, __version__
from .config import (
    NOTES_FILE,
    SIZE_PRESETS,
    PetConfig,
    load_config,
    save_config,
    set_autostart,
)
from .pet_engine import PetEngine, WorkArea
from .renderer import render_scene
from .sound import SoundEngine
from .system_tools import (
    format_clock_quip,
    format_stats_quip,
    is_active_window_fullscreen,
    open_antigravity_cli,
    open_terminal,
    read_system_stats,
    send_notification,
    take_screenshot,
    time_greeting,
)


def _find_icon_path() -> Path | None:
    candidates = [
        Path.home() / ".local" / "share" / "antigravity-desktop-pet" / "assets" / "antigravity-pet-128.png",
        Path(__file__).resolve().parent.parent / "assets" / "antigravity-pet-128.png",
        Path.home() / ".local" / "share" / "icons" / "hicolor" / "64x64" / "apps" / "antigravity-desktop-pet.png",
    ]
    for p in candidates:
        if p.exists():
            return p
    return None


def _find_exec_path() -> str:
    installed = Path.home() / ".local" / "bin" / "antigravity-desktop-pet"
    if installed.exists():
        return str(installed)
    return str(Path(__file__).resolve().parent.parent / "bin" / "antigravity-desktop-pet")


class AntigravityPetApp:
    def __init__(self) -> None:
        self.cfg: PetConfig = load_config()
        self.icon_path = _find_icon_path()
        self.sound = SoundEngine(enabled=self.cfg.sound_enabled)

        self.workarea = self._detect_workarea()
        self.engine = PetEngine(
            workarea=self.workarea,
            pet_size=self.cfg.pixel_size,
            zero_g_mode=self.cfg.zero_g_mode,
            follow_cursor=self.cfg.follow_cursor,
            quips_enabled=self.cfg.quips_enabled,
            energy=self.cfg.energy,
            happiness=self.cfg.happiness,
            snacks_eaten=self.cfg.snacks_eaten,
            total_clicks=self.cfg.total_clicks,
            on_sound=self.sound.play,
            on_timer_done=self._on_timer_done,
            on_break_reminder=self._on_break_reminder,
        )
        self.engine.set_break_reminder(self.cfg.break_reminder_minutes)

        self.hidden_by_user = False
        self.hidden_by_fullscreen = False
        self._low_battery_warned = False
        self._last_tick = time.monotonic()

        # Drag / Click Tracking
        self._press_active = False
        self._press_start_root = (0.0, 0.0)
        self._drag_offset = (0.0, 0.0)
        self._last_drag_time = 0.0
        self._did_drag = False

        # Overlay-Fenstermaße
        self.win_w = 290
        self.win_h = 250
        self.mascot_cx = self.win_w * 0.5
        self.mascot_cy = self.win_h - self.engine.pet_size * 0.62

        self._build_window()
        self._build_tray()
        self._update_window_geometry()
        self._sync_window_position()

        # Begrüßung
        self.engine.say(time_greeting(), duration=5.5, force=True)
        self.engine.spawn_particles("sparkle", 10)
        self.sound.play("hover")

        # 60 FPS Animations-Loop
        GLib.timeout_add(16, self._on_tick)
        # Periodischer System-/Fullscreen-/Config-Check (alle 2s)
        GLib.timeout_add_seconds(2, self._on_slow_check)
        # Periodisches Speichern (alle 30s)
        GLib.timeout_add_seconds(30, self._on_periodic_save)

    def _detect_workarea(self) -> WorkArea:
        display = Gdk.Display.get_default()
        if display:
            monitor = display.get_primary_monitor() or display.get_monitor(0)
            if monitor:
                wa = monitor.get_workarea()
                if wa.width > 100 and wa.height > 100:
                    return WorkArea(x=wa.x, y=wa.y, width=wa.width, height=wa.height)
                geo = monitor.get_geometry()
                return WorkArea(x=geo.x, y=geo.y, width=geo.width, height=max(200, geo.height - 34))
        return WorkArea(0, 0, 1920, 1040)

    def _get_cursor_position(self) -> tuple[float, float] | None:
        try:
            display = Gdk.Display.get_default()
            if not display:
                return None
            seat = display.get_default_seat()
            if not seat:
                return None
            pointer = seat.get_pointer()
            if not pointer:
                return None
            _, rx, ry = pointer.get_position()
            return (float(rx), float(ry))
        except Exception:
            return None

    def _build_window(self) -> None:
        self.window = Gtk.Window(type=Gtk.WindowType.TOPLEVEL)
        self.window.set_title(__app_name__)
        self.window.set_decorated(False)
        self.window.set_skip_taskbar_hint(True)
        self.window.set_skip_pager_hint(True)
        self.window.set_keep_above(True)
        self.window.set_accept_focus(False)
        self.window.set_resizable(False)
        self.window.set_type_hint(Gdk.WindowTypeHint.UTILITY)
        self.window.stick()
        self.window.set_app_paintable(True)

        screen = self.window.get_screen()
        visual = screen.get_rgba_visual()
        if visual is not None and screen.is_composited():
            self.window.set_visual(visual)

        self.drawing_area = Gtk.DrawingArea()
        self.drawing_area.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.BUTTON_RELEASE_MASK
            | Gdk.EventMask.POINTER_MOTION_MASK
        )
        self.drawing_area.connect("draw", self._on_draw)
        self.drawing_area.connect("button-press-event", self._on_button_press)
        self.drawing_area.connect("button-release-event", self._on_button_release)
        self.drawing_area.connect("motion-notify-event", self._on_motion_notify)

        self.window.add(self.drawing_area)
        self.window.connect("destroy", self.quit)
        self.window.show_all()

    def _update_window_geometry(self) -> None:
        ps = self.engine.pet_size
        self.win_w = max(290, ps * 2 + 70)
        self.win_h = max(250, ps * 2 + 95)
        self.mascot_cx = self.win_w * 0.5
        self.mascot_cy = self.win_h - ps * 0.62
        self.window.set_size_request(self.win_w, self.win_h)
        self.window.resize(self.win_w, self.win_h)
        self._apply_input_mask()

    def _apply_input_mask(self) -> None:
        """Nur die Maskottchen-Figur fängt Mausklicks ab; alles drumherum ist click-through."""
        ps = self.engine.pet_size
        hit_r = int(ps * 0.54)
        rect = cairo.RectangleInt(
            int(self.mascot_cx - hit_r),
            int(self.mascot_cy - hit_r),
            hit_r * 2,
            hit_r * 2,
        )
        region = cairo.Region(rect)
        try:
            self.window.input_shape_combine_region(region)
        except Exception:
            pass

    def _sync_window_position(self) -> None:
        wx = int(round(self.engine.x - self.mascot_cx))
        wy = int(round(self.engine.y - self.mascot_cy))
        self.window.move(wx, wy)

    def _build_tray(self) -> None:
        self.tray = None
        try:
            if self.icon_path and self.icon_path.exists():
                self.tray = Gtk.StatusIcon.new_from_file(str(self.icon_path))
            else:
                self.tray = Gtk.StatusIcon.new_from_icon_name("applications-science")
            self.tray.set_tooltip_text(f"{__app_name__} v{__version__}\nLinksklick: Winken · Rechtsklick: Menü")
            self.tray.connect("activate", self._on_tray_activate)
            self.tray.connect("popup-menu", self._on_tray_popup)
        except Exception:
            self.tray = None

    def _on_tray_activate(self, _icon: object) -> None:
        if self.hidden_by_user:
            self.hidden_by_user = False
            self._update_visibility()
        self.engine.trigger_jump(with_quip=False)
        self.engine.say("Hier bin ich! ✨", 3.2, force=True)

    def _on_tray_popup(self, _icon: object, button: int, activate_time: int) -> None:
        menu = self._build_context_menu()
        menu.popup(None, None, Gtk.StatusIcon.position_menu, self.tray, button, activate_time)

    # --- Drawing & Main Loop ---

    def _on_draw(self, _widget: Gtk.Widget, ctx: cairo.Context) -> bool:
        render_scene(ctx, self.engine, self.win_w, self.win_h, self.mascot_cx, self.mascot_cy)
        return False

    def _on_tick(self) -> bool:
        now = time.monotonic()
        dt = now - self._last_tick
        self._last_tick = now

        cursor = self._get_cursor_position()
        cx, cy = cursor if cursor else (None, None)
        self.engine.tick(dt, cx, cy)

        if self.window.get_visible():
            self._sync_window_position()
            self.drawing_area.queue_draw()
        return True

    def _on_slow_check(self) -> bool:
        # Workarea aktualisieren (z. B. nach Monitor-Änderung)
        wa = self._detect_workarea()
        if wa != self.workarea:
            self.workarea = wa
            self.engine.update_workarea(wa)

        # Vollbild-Erkennung
        if self.cfg.hide_on_fullscreen:
            fs = is_active_window_fullscreen()
            if fs != self.hidden_by_fullscreen:
                self.hidden_by_fullscreen = fs
                self._update_visibility()
        elif self.hidden_by_fullscreen:
            self.hidden_by_fullscreen = False
            self._update_visibility()

        # Akku-Warnung (< 16% und nicht am Laden)
        if not self._low_battery_warned:
            stats = read_system_stats()
            if stats.battery_percent is not None and not stats.battery_charging and stats.battery_percent <= 15:
                self._low_battery_warned = True
                self.engine.say(f"🔋 Akku niedrig ({stats.battery_percent}%)! Zeit fürs Ladegerät!", 6.0, force=True)
                send_notification(
                    "Antigravity Akku-Warnung",
                    f"Dein Akku liegt bei {stats.battery_percent}%.",
                    str(self.icon_path) if self.icon_path else None,
                )
        return True

    def _on_periodic_save(self) -> bool:
        self._save_state()
        return True

    def _update_visibility(self) -> None:
        should_show = not self.hidden_by_user and not self.hidden_by_fullscreen
        if should_show:
            self.window.show_all()
            self._apply_input_mask()
            self._sync_window_position()
        else:
            self.window.hide()

    # --- Maus-Interaktion auf dem Tierchen ---

    def _on_button_press(self, _widget: Gtk.Widget, event: Gdk.EventButton) -> bool:
        if event.button == 3:
            menu = self._build_context_menu()
            menu.popup_at_pointer(event)
            return True

        if event.button == 1:
            if event.type == Gdk.EventType._2BUTTON_PRESS:
                self._press_active = False
                self._did_drag = False
                self.engine.on_double_click()
                return True

            self._press_active = True
            self._did_drag = False
            self._press_start_root = (event.x_root, event.y_root)
            self._drag_offset = (self.engine.x - event.x_root, self.engine.y - event.y_root)
            self._last_drag_time = time.monotonic()
            return True
        return False

    def _on_motion_notify(self, _widget: Gtk.Widget, event: Gdk.EventMotion) -> bool:
        if not self._press_active:
            return False

        dx = event.x_root - self._press_start_root[0]
        dy = event.y_root - self._press_start_root[1]
        if not self._did_drag and math.hypot(dx, dy) > 7.0:
            self._did_drag = True
            self.engine.on_drag_start()

        if self._did_drag:
            now = time.monotonic()
            dt = now - self._last_drag_time
            self._last_drag_time = now
            tx = event.x_root + self._drag_offset[0]
            ty = event.y_root + self._drag_offset[1]
            self.engine.on_drag_move(tx, ty, dt)
        return True

    def _on_button_release(self, _widget: Gtk.Widget, event: Gdk.EventButton) -> bool:
        if event.button == 1 and self._press_active:
            self._press_active = False
            if self._did_drag:
                self.engine.on_drag_end()
                self._did_drag = False
            else:
                self.engine.on_click()
            return True
        return False

    # --- Callbacks & Dialoge ---

    def _on_timer_done(self, label: str) -> None:
        send_notification(
            "Antigravity Timer abgelaufen! ⏰",
            f"Dein Timer „{label}“ ist fertig.",
            str(self.icon_path) if self.icon_path else None,
        )

    def _on_break_reminder(self) -> None:
        send_notification(
            "Antigravity Pausen-Erinnerung 💧",
            "Kurz aufstehen, Augen entspannen & etwas trinken!",
            str(self.icon_path) if self.icon_path else None,
        )

    def _show_quick_note_dialog(self) -> None:
        dialog = Gtk.Dialog(title="Antigravity Schnell-Notiz", flags=0)
        dialog.add_buttons(
            Gtk.STOCK_CANCEL,
            Gtk.ResponseType.CANCEL,
            "Speichern",
            Gtk.ResponseType.OK,
        )
        dialog.set_default_size(400, 170)
        dialog.set_position(Gtk.WindowPosition.CENTER)
        dialog.set_keep_above(True)

        box = dialog.get_content_area()
        box.set_spacing(8)
        box.set_border_width(12)

        lbl = Gtk.Label(label=f"Notiz wird in {NOTES_FILE} gespeichert:")
        lbl.set_xalign(0.0)
        box.pack_start(lbl, False, False, 0)

        text_view = Gtk.TextView()
        text_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        scroll.set_min_content_height(90)
        scroll.add(text_view)
        box.pack_start(scroll, True, True, 0)

        dialog.show_all()
        resp = dialog.run()
        if resp == Gtk.ResponseType.OK:
            buf = text_view.get_buffer()
            text = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), True).strip()
            if text:
                try:
                    NOTES_FILE.parent.mkdir(parents=True, exist_ok=True)
                    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
                    with NOTES_FILE.open("a", encoding="utf-8") as fh:
                        fh.write(f"[{stamp}] {text}\n")
                    self.engine.trigger_celebrate("Notiz gespeichert! 📝✨")
                except Exception as exc:
                    self.engine.say(f"Fehler beim Speichern: {exc}", 4.0, force=True)
        dialog.destroy()

    def _show_custom_timer_dialog(self) -> None:
        dialog = Gtk.Dialog(title="Antigravity Eigener Timer", flags=0)
        dialog.add_buttons(
            Gtk.STOCK_CANCEL,
            Gtk.ResponseType.CANCEL,
            "Starten",
            Gtk.ResponseType.OK,
        )
        dialog.set_default_size(300, 110)
        dialog.set_position(Gtk.WindowPosition.CENTER)
        dialog.set_keep_above(True)

        box = dialog.get_content_area()
        box.set_spacing(8)
        box.set_border_width(12)

        lbl = Gtk.Label(label="Dauer in Minuten:")
        lbl.set_xalign(0.0)
        box.pack_start(lbl, False, False, 0)

        spin = Gtk.SpinButton.new_with_range(1, 240, 1)
        spin.set_value(15)
        box.pack_start(spin, False, False, 0)

        dialog.show_all()
        resp = dialog.run()
        if resp == Gtk.ResponseType.OK:
            mins = int(spin.get_value())
            self.engine.start_timer(mins, f"{mins} Min Timer")
        dialog.destroy()

    # --- Kontextmenü (Deutsch) ---

    def _add_item(self, menu: Gtk.Menu, label: str, callback) -> Gtk.MenuItem:
        item = Gtk.MenuItem(label=label)
        item.connect("activate", lambda _w: callback())
        menu.append(item)
        return item

    def _add_check(self, menu: Gtk.Menu, label: str, active: bool, callback) -> Gtk.CheckMenuItem:
        item = Gtk.CheckMenuItem(label=label)
        item.set_active(active)
        item.connect("toggled", lambda w: callback(w.get_active()))
        menu.append(item)
        return item

    def _build_context_menu(self) -> Gtk.Menu:
        menu = Gtk.Menu()

        # Status-Header
        header = Gtk.MenuItem(
            label=f"🚀 Antigravity · ⚡ {int(self.engine.energy)}% · 💙 {int(self.engine.happiness)}%"
        )
        header.set_sensitive(False)
        menu.append(header)
        menu.append(Gtk.SeparatorMenuItem())

        # Interaktion & Tricks
        self._add_item(menu, "⚡ Energie-Snack füttern", self.engine.trigger_feed)
        self._add_item(menu, "💙 Streicheln", self.engine.trigger_pet)

        tricks_item = Gtk.MenuItem(label="✨ Antigravity-Tricks")
        tricks_sub = Gtk.Menu()
        self._add_item(tricks_sub, "🛸 Schwebeflug starten", self.engine.trigger_float)
        self._add_item(tricks_sub, "🙃 Schwerkraft invertieren", self.engine.trigger_gravity_flip)
        self._add_item(tricks_sub, "🚀 Raketen-Sprung", self.engine.trigger_jump)
        self._add_item(tricks_sub, "🎉 Konfetti-Jubel", self.engine.trigger_celebrate)
        self._add_item(tricks_sub, "🌙 Power-Nap", self.engine.trigger_sleep)
        tricks_item.set_submenu(tricks_sub)
        menu.append(tricks_item)

        menu.append(Gtk.SeparatorMenuItem())

        # Nützliche Funktionen
        self._add_item(menu, "💻 PC-Status prüfen", self._action_system_status)
        self._add_item(menu, "🕒 Uhrzeit & Datum", self._action_clock)

        timer_item = Gtk.MenuItem(label="⏱ Timer / Pomodoro")
        timer_sub = Gtk.Menu()
        for mins, title in (
            (1, "1 Minute"),
            (5, "5 Minuten (Kurze Pause)"),
            (10, "10 Minuten"),
            (25, "25 Minuten (Pomodoro)"),
            (45, "45 Minuten (Fokus)"),
        ):
            self._add_item(timer_sub, title, lambda m=mins, t=title: self.engine.start_timer(m, t))
        self._add_item(timer_sub, "Eigener Timer…", self._show_custom_timer_dialog)
        if self.engine.timer_active:
            timer_sub.append(Gtk.SeparatorMenuItem())
            self._add_item(timer_sub, "⏹ Aktiven Timer stoppen", self.engine.cancel_timer)
        timer_item.set_submenu(timer_sub)
        menu.append(timer_item)

        break_item = Gtk.MenuItem(label="💧 Pausen-Erinnerung")
        break_sub = Gtk.Menu()
        for mins, label in (
            (0, "Aus"),
            (30, "Alle 30 Minuten"),
            (45, "Alle 45 Minuten"),
            (60, "Alle 60 Minuten"),
        ):
            prefix = "✓ " if self.cfg.break_reminder_minutes == mins else "   "
            self._add_item(break_sub, f"{prefix}{label}", lambda m=mins: self._set_break_reminder(m))
        break_item.set_submenu(break_sub)
        menu.append(break_item)

        tools_item = Gtk.MenuItem(label="🧰 Schnell-Werkzeuge")
        tools_sub = Gtk.Menu()
        self._add_item(tools_sub, "📝 Schnell-Notiz schreiben…", self._show_quick_note_dialog)
        self._add_item(tools_sub, "🤖 Antigravity CLI öffnen", self._action_open_agy)
        self._add_item(tools_sub, "🖥 Terminal öffnen", self._action_open_terminal)
        self._add_item(tools_sub, "📷 Screenshot-Auswahl", self._action_screenshot)
        tools_item.set_submenu(tools_sub)
        menu.append(tools_item)

        menu.append(Gtk.SeparatorMenuItem())

        # Einstellungen
        settings_item = Gtk.MenuItem(label="⚙ Einstellungen")
        settings_sub = Gtk.Menu()

        size_item = Gtk.MenuItem(label="📏 Größe")
        size_sub = Gtk.Menu()
        for key, label in (("klein", "Klein (84 px)"), ("mittel", "Mittel (112 px)"), ("gross", "Groß (148 px)")):
            prefix = "✓ " if self.cfg.size == key else "   "
            self._add_item(size_sub, f"{prefix}{label}", lambda k=key: self._set_size(k))
        size_item.set_submenu(size_sub)
        settings_sub.append(size_item)

        self._add_check(settings_sub, "🌌 Dauer-Schwerelosigkeit", self.cfg.zero_g_mode, self._toggle_zero_g)
        self._add_check(settings_sub, "🖱 Maus folgen", self.cfg.follow_cursor, self._toggle_follow_cursor)
        self._add_check(settings_sub, "💬 Sprüche anzeigen", self.cfg.quips_enabled, self._toggle_quips)
        self._add_check(settings_sub, "🔊 Sounds aktiviert", self.cfg.sound_enabled, self._toggle_sound)
        self._add_check(settings_sub, "🎬 Bei Vollbild verstecken", self.cfg.hide_on_fullscreen, self._toggle_fullscreen_hide)
        self._add_check(settings_sub, "🚀 Autostart beim Anmelden", self.cfg.autostart, self._toggle_autostart)

        settings_item.set_submenu(settings_sub)
        menu.append(settings_item)

        self._add_item(
            menu,
            "▶ Weiterlaufen" if self.engine.paused else "⏸ Pausieren",
            self._toggle_pause,
        )
        self._add_item(
            menu,
            "👁 Anzeigen" if self.hidden_by_user else "🙈 Verstecken",
            self._toggle_hide,
        )
        menu.append(Gtk.SeparatorMenuItem())
        self._add_item(menu, "❌ Beenden", self.quit)

        menu.show_all()
        return menu

    # --- Menü-Aktionen ---

    def _action_system_status(self) -> None:
        stats = read_system_stats()
        self.engine.trigger_scan(format_stats_quip(stats))

    def _action_clock(self) -> None:
        self.engine.say(format_clock_quip(), duration=4.5, force=True)
        self.sound.play("chirp")

    def _action_open_agy(self) -> None:
        if open_antigravity_cli():
            self.engine.say("Antigravity CLI startet! 🤖✨", 3.5, force=True)
            self.sound.play("hover")
        else:
            self.engine.say("Konnte Terminal/agy nicht starten.", 3.5, force=True)

    def _action_open_terminal(self) -> None:
        if open_terminal():
            self.engine.say("Terminal geöffnet! 🖥", 3.0, force=True)
            self.sound.play("chirp")

    def _action_screenshot(self) -> None:
        if take_screenshot():
            self.engine.say("Screenshot-Werkzeug bereit! 📷", 3.0, force=True)

    def _set_size(self, key: str) -> None:
        if key not in SIZE_PRESETS:
            return
        self.cfg.size = key
        self.engine.pet_size = self.cfg.pixel_size
        self.engine.update_workarea(self.workarea)
        self._update_window_geometry()
        self._sync_window_position()
        self._save_state()

    def _set_break_reminder(self, minutes: int) -> None:
        self.cfg.break_reminder_minutes = minutes
        self.engine.set_break_reminder(minutes)
        if minutes > 0:
            self.engine.say(f"💧 Pausen-Erinnerung alle {minutes} Min aktiv!", 3.5, force=True)
        else:
            self.engine.say("💧 Pausen-Erinnerung ausgeschaltet.", 2.8, force=True)
        self._save_state()

    def _toggle_zero_g(self, active: bool) -> None:
        self.cfg.zero_g_mode = active
        self.engine.zero_g_mode = active
        if active:
            self.engine.trigger_float(with_quip=False)
            self.engine.say("🌌 Dauer-Schwerelosigkeit AN!", 3.4, force=True)
        else:
            self.engine.say("🌍 Normale Schwerkraft wieder an.", 3.0, force=True)
        self._save_state()

    def _toggle_follow_cursor(self, active: bool) -> None:
        self.cfg.follow_cursor = active
        self.engine.follow_cursor = active
        self.engine.say("🖱 Ich folge deiner Maus!" if active else "Ich spaziere wieder frei.", 3.0, force=True)
        self._save_state()

    def _toggle_quips(self, active: bool) -> None:
        self.cfg.quips_enabled = active
        self.engine.quips_enabled = active
        self._save_state()

    def _toggle_sound(self, active: bool) -> None:
        self.cfg.sound_enabled = active
        self.sound.enabled = active
        if active:
            self.sound.play("chirp")
        self._save_state()

    def _toggle_fullscreen_hide(self, active: bool) -> None:
        self.cfg.hide_on_fullscreen = active
        self._save_state()

    def _toggle_autostart(self, active: bool) -> None:
        self.cfg.autostart = active
        icon_str = str(self.icon_path) if self.icon_path else "antigravity-desktop-pet"
        set_autostart(active, _find_exec_path(), icon_str)
        self._save_state()

    def _toggle_pause(self) -> None:
        self.engine.paused = not self.engine.paused
        self.engine.say("⏸ Pausiert." if self.engine.paused else "▶ Weiter geht's!", 2.5, force=True)

    def _toggle_hide(self) -> None:
        self.hidden_by_user = not self.hidden_by_user
        self._update_visibility()

    def _save_state(self) -> None:
        self.cfg.energy = self.engine.energy
        self.cfg.happiness = self.engine.happiness
        self.cfg.snacks_eaten = self.engine.snacks_eaten
        self.cfg.total_clicks = self.engine.total_clicks
        save_config(self.cfg)

    def quit(self, *_args: object) -> None:
        self._save_state()
        Gtk.main_quit()


def _acquire_single_instance_lock() -> object | None:
    lock_path = Path.home() / ".cache" / "antigravity-desktop-pet.lock"
    try:
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        fh = lock_path.open("w", encoding="utf-8")
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        fh.write(f"{os.getpid()}\n")
        fh.flush()
        return fh
    except OSError:
        return None


def main() -> int:
    lock = _acquire_single_instance_lock()
    if lock is None:
        print("Antigravity Desktop-Tier läuft bereits.", file=sys.stderr)
        return 0

    signal.signal(signal.SIGINT, lambda *_: Gtk.main_quit())
    signal.signal(signal.SIGTERM, lambda *_: Gtk.main_quit())

    _app = AntigravityPetApp()
    Gtk.main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
