"""Headless-Tests für Physik, Zustandsmaschine, Rendering, Config & Systeminfos."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import cairo

from antigravity_pet.config import PetConfig, load_config, save_config
from antigravity_pet.pet_engine import PetEngine, PetState, WorkArea
from antigravity_pet.renderer import render_scene
from antigravity_pet.sound import SOUND_PRESETS, _synthesize_wav
from antigravity_pet.system_tools import format_clock_quip, format_stats_quip, read_system_stats, time_greeting


class TestAntigravityPet(unittest.TestCase):
    def test_walk_and_wall_bounce(self) -> None:
        eng = PetEngine(workarea=WorkArea(0, 0, 800, 600), pet_size=100)
        eng.set_state(PetState.WALK, 10.0)
        eng.x = eng.max_x - 2
        eng.vx = 120.0
        eng.facing = 1
        eng.tick(0.05)
        self.assertEqual(eng.facing, -1)
        self.assertLess(eng.vx, 0)

    def test_drag_and_throw_physics(self) -> None:
        eng = PetEngine(workarea=WorkArea(0, 0, 1000, 800), pet_size=100)
        eng.on_drag_start()
        self.assertEqual(eng.state, PetState.DRAG)
        eng.on_drag_move(500.0, 300.0, 0.02)
        eng.on_drag_move(560.0, 220.0, 0.02)
        eng.on_drag_end()
        self.assertFalse(eng.dragging)
        self.assertEqual(eng.state, PetState.JUMP)
        # Schwerkraft zieht es wieder nach unten
        for _ in range(180):
            eng.tick(0.02)
        self.assertAlmostEqual(eng.y, eng.floor_y, delta=5.0)

    def test_rapid_click_triggers_dizzy(self) -> None:
        eng = PetEngine()
        t = 100.0
        for i in range(5):
            eng.on_click(now=t + i * 0.15)
        self.assertEqual(eng.state, PetState.DIZZY)

    def test_feed_and_pet_increase_stats(self) -> None:
        eng = PetEngine(energy=50.0, happiness=50.0)
        eng.trigger_feed()
        self.assertGreater(eng.energy, 70.0)
        self.assertEqual(eng.snacks_eaten, 1)
        eng.trigger_pet()
        self.assertGreater(eng.happiness, 60.0)

    def test_timer_completion_callback(self) -> None:
        done_labels: list[str] = []
        eng = PetEngine(on_timer_done=done_labels.append)
        eng.start_timer(0.05, "Kurztest")
        self.assertTrue(eng.timer_active)
        self.assertTrue(eng.timer_badge_text().startswith("⏱ "))
        for _ in range(80):
            eng.tick(0.05)
        self.assertFalse(eng.timer_active)
        self.assertEqual(done_labels, ["Kurztest"])

    def test_render_all_states_offscreen(self) -> None:
        eng = PetEngine(pet_size=112)
        eng.say("Hallo Antigravity! 🚀", 5.0, force=True)
        eng.start_timer(5, "5 Min")
        eng.spawn_particles("confetti", 8)
        eng.spawn_particles("heart", 4)
        eng.spawn_particles("zzz", 2)
        eng.spawn_particles("ring", 1)

        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 320, 260)
        ctx = cairo.Context(surface)
        for st in PetState:
            eng.set_state(st, 3.0)
            eng.tick(0.03, cursor_x=eng.x + 60, cursor_y=eng.y - 40)
            render_scene(ctx, eng, 320, 260, 160.0, 185.0)
        # Prüfen, dass tatsächlich Pixel gezeichnet wurden (nicht komplett leer)
        data = bytes(surface.get_data())
        self.assertTrue(any(b != 0 for b in data))

    def test_config_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            cfg = PetConfig(size="gross", zero_g_mode=True, snacks_eaten=7, break_reminder_minutes=45)
            save_config(cfg, cfg_path)
            loaded = load_config(cfg_path)
            self.assertEqual(loaded.size, "gross")
            self.assertTrue(loaded.zero_g_mode)
            self.assertEqual(loaded.snacks_eaten, 7)
            self.assertEqual(loaded.break_reminder_minutes, 45)

    def test_system_tools_and_sounds(self) -> None:
        stats = read_system_stats()
        self.assertGreater(stats.ram_total_gb, 0.0)
        self.assertIn("RAM", format_stats_quip(stats))
        self.assertIn("Uhr", format_clock_quip())
        self.assertTrue(len(time_greeting()) > 5)
        for name, notes in SOUND_PRESETS.items():
            wav = _synthesize_wav(notes)
            self.assertTrue(wav.startswith(b"RIFF"), msg=f"Invalid WAV for {name}")


if __name__ == "__main__":
    unittest.main()
