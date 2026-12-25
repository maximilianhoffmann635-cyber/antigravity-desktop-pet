"""Physik, Verhalten, Partikel & Zustandsmaschine für das Antigravity Desktop-Tierchen."""

from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable


class PetState(str, Enum):
    IDLE = "idle"
    WALK = "walk"
    RUN = "run"
    FLOAT = "float"
    JUMP = "jump"
    DRAG = "drag"
    PET = "pet"
    SLEEP = "sleep"
    EAT = "eat"
    CELEBRATE = "celebrate"
    SCAN = "scan"
    DIZZY = "dizzy"
    GRAVITY_FLIP = "gravity_flip"


@dataclass
class Particle:
    x: float  # relativ zum Mascot-Zentrum (in Pixeln)
    y: float
    vx: float
    vy: float
    kind: str  # sparkle, heart, confetti, zzz, thruster, crumb, ring
    life: float
    max_life: float
    size: float
    color: tuple[float, float, float]
    rotation: float = 0.0
    vrot: float = 0.0


@dataclass
class WorkArea:
    x: int = 0
    y: int = 0
    width: int = 1920
    height: int = 1040


CLICK_QUIPS = [
    "Schwerkraft? Optional! ✨",
    "Antigravity online – was bauen wir heute? 🚀",
    "Ich schwebe über allen Bugs.",
    "Null Gravitation, 100% Produktivität!",
    "Boop! Das kitzelt am Kraftfeld!",
    "XFCE fühlt sich so schön federleicht an.",
    "Kaffee + Code = Orbit erreicht. ☕",
    "Falls dein Code crasht – ich fange ihn auf!",
    "Bereit für den nächsten Geistesblitz? ⚡",
    "Hey! Brauchst du einen Timer oder System-Check?",
    "Rechtsklick auf mich für alle Funktionen!",
    "Manchmal muss man Dinge einfach schweben lassen.",
    "0 Bugs im Sektor gesichtet. (Meistens.)",
    "Ich hab dein Desktop im Blick! 👀",
]

IDLE_QUIPS = [
    "Alles ruhig im Orbit… 🌌",
    "Lust auf eine 25-Min-Pomodoro-Runde?",
    "Tipp: Du kannst mich hochheben und werfen!",
    "Streichle mich mit der Maus für Extra-Laune! 💙",
    "Zieh mich hoch – ich teste die Schwerkraft!",
    "Doppelklick mich für einen Raketen-Boost! 🚀",
]

PET_QUIPS = [
    "Aww, das tut gut! 💙",
    "*schnurrt in Antigravity* ✨",
    "Energie-Level steigt! ♥",
    "Beste Streicheleinheit im Universum!",
]

EAT_QUIPS = [
    "Nom nom! Plasmakuchen! ⚡",
    "Lecker! +25% Antigravity-Energie! 🍪",
    "Köstlicher Quanten-Snack! ✨",
]

THROW_QUIPS = [
    "Weeeeeee!! 🚀",
    "Schwerelosigkeit aktiviert!",
    "Flugmodus: AN! ✨",
    "Achtung, tief fliegendes Logo!",
]

BONK_QUIPS = [
    "Bonk! Bildschirmrand gefunden.",
    "Autsch, die Wand war stabiler als gedacht!",
    "Abpraller 10/10! 💫",
]

DIZZY_QUIPS = [
    "Whoa! Rate Limit erreicht! 🌀",
    "Alles dreht sich im Orbit… @_@",
    "Zu viele Klicks pro Sekunde!! 💫",
]

FLIP_QUIPS = [
    "Schwerkraft invertiert! 🙃",
    "Hallo von der Decke! 🌌",
    "Antigravity auf Maximum!",
]


@dataclass
class PetEngine:
    workarea: WorkArea = field(default_factory=WorkArea)
    pet_size: int = 112
    zero_g_mode: bool = False
    follow_cursor: bool = False
    quips_enabled: bool = True
    paused: bool = False

    # Position des Mascot-Mittelpunkts auf dem Bildschirm (globale Koordinaten)
    x: float = 400.0
    y: float = 800.0
    vx: float = 0.0
    vy: float = 0.0
    facing: int = 1  # 1 = rechts, -1 = links

    state: PetState = PetState.IDLE
    state_time: float = 0.0
    state_duration: float = 3.0
    total_time: float = 0.0

    # Squash & Stretch / Neigung / Blinzeln
    squash_x: float = 1.0
    squash_y: float = 1.0
    tilt: float = 0.0
    blink_timer: float = 2.8
    blink_amount: float = 0.0  # 0 = offen, 1 = zu
    look_x: float = 0.0  # -1..1
    look_y: float = 0.0  # -1..1
    upside_down: float = 0.0  # 0..1 Smooth-Flip

    # Stats
    energy: float = 92.0
    happiness: float = 95.0
    snacks_eaten: int = 0
    total_clicks: int = 0

    # Drag & Interaction
    dragging: bool = False
    drag_vx: float = 0.0
    drag_vy: float = 0.0
    _click_times: list[float] = field(default_factory=list)
    _pet_accum: float = 0.0
    _last_hover_x: float | None = None
    _idle_since_interaction: float = 0.0
    _next_idle_quip: float = 45.0

    # Speech bubble
    speech_text: str = ""
    speech_timer: float = 0.0

    # Timer / Pomodoro
    timer_remaining: float = 0.0
    timer_label: str = ""
    timer_active: bool = False

    # Break reminder
    break_interval_secs: float = 0.0
    break_elapsed_secs: float = 0.0

    # Particles
    particles: list[Particle] = field(default_factory=list)
    _particle_accum: float = 0.0

    # Callbacks (optional, von App verdrahtet)
    on_sound: Callable[[str], None] | None = None
    on_timer_done: Callable[[str], None] | None = None
    on_break_reminder: Callable[[], None] | None = None

    def __post_init__(self) -> None:
        self.reset_to_floor()

    @property
    def floor_y(self) -> float:
        return float(self.workarea.y + self.workarea.height - self.pet_size * 0.52)

    @property
    def ceiling_y(self) -> float:
        return float(self.workarea.y + self.pet_size * 0.62)

    @property
    def min_x(self) -> float:
        return float(self.workarea.x + self.pet_size * 0.55)

    @property
    def max_x(self) -> float:
        return float(self.workarea.x + self.workarea.width - self.pet_size * 0.55)

    def reset_to_floor(self) -> None:
        self.x = max(self.min_x, min(self.max_x, self.workarea.x + self.workarea.width * 0.72))
        self.y = self.floor_y
        self.vx = 0.0
        self.vy = 0.0

    def update_workarea(self, wa: WorkArea) -> None:
        was_on_floor = abs(self.y - self.floor_y) < 12.0
        self.workarea = wa
        self.x = max(self.min_x, min(self.max_x, self.x))
        if was_on_floor:
            self.y = self.floor_y
        else:
            self.y = max(self.ceiling_y, min(self.floor_y, self.y))

    def _play(self, sound_name: str) -> None:
        if self.on_sound:
            self.on_sound(sound_name)

    def say(self, text: str, duration: float = 4.2, force: bool = False) -> None:
        if not self.quips_enabled and not force:
            return
        self.speech_text = text
        self.speech_timer = duration

    def set_state(self, new_state: PetState, duration: float | None = None) -> None:
        self.state = new_state
        self.state_time = 0.0
        if duration is not None:
            self.state_duration = duration
        else:
            defaults = {
                PetState.IDLE: random.uniform(2.0, 4.5),
                PetState.WALK: random.uniform(2.8, 6.2),
                PetState.RUN: random.uniform(1.6, 3.0),
                PetState.FLOAT: random.uniform(4.0, 7.5),
                PetState.JUMP: 1.5,
                PetState.PET: 1.8,
                PetState.SLEEP: random.uniform(12.0, 24.0),
                PetState.EAT: 2.8,
                PetState.CELEBRATE: 3.2,
                PetState.SCAN: 3.0,
                PetState.DIZZY: 2.8,
                PetState.GRAVITY_FLIP: 5.0,
            }
            self.state_duration = defaults.get(new_state, 3.0)

    def spawn_particles(self, kind: str, count: int = 1, spread_x: float = 24.0, spread_y: float = 20.0) -> None:
        palette_confetti = [
            (0.26, 0.52, 0.96),
            (0.0, 0.85, 1.0),
            (0.63, 0.26, 0.96),
            (0.20, 0.90, 0.60),
            (1.0, 0.78, 0.20),
            (1.0, 0.35, 0.55),
        ]
        for _ in range(count):
            if len(self.particles) > 85:
                self.particles.pop(0)
            px = random.uniform(-spread_x, spread_x)
            py = random.uniform(-spread_y, spread_y)
            if kind == "heart":
                p = Particle(
                    x=px,
                    y=-self.pet_size * 0.25 + py * 0.3,
                    vx=random.uniform(-20, 20),
                    vy=random.uniform(-75, -45),
                    kind="heart",
                    life=1.25,
                    max_life=1.25,
                    size=random.uniform(7, 11),
                    color=(1.0, 0.32, 0.56),
                )
            elif kind == "confetti":
                p = Particle(
                    x=px * 0.5,
                    y=-self.pet_size * 0.2,
                    vx=random.uniform(-130, 130),
                    vy=random.uniform(-190, -70),
                    kind="confetti",
                    life=random.uniform(1.1, 1.8),
                    max_life=1.8,
                    size=random.uniform(5, 8),
                    color=random.choice(palette_confetti),
                    rotation=random.uniform(0, math.tau),
                    vrot=random.uniform(-8, 8),
                )
            elif kind == "zzz":
                p = Particle(
                    x=self.facing * self.pet_size * 0.22,
                    y=-self.pet_size * 0.35,
                    vx=self.facing * random.uniform(8, 18),
                    vy=random.uniform(-34, -22),
                    kind="zzz",
                    life=1.9,
                    max_life=1.9,
                    size=random.uniform(11, 15),
                    color=(0.65, 0.85, 1.0),
                )
            elif kind == "thruster":
                p = Particle(
                    x=random.uniform(-14, 14),
                    y=self.pet_size * 0.36,
                    vx=random.uniform(-22, 22),
                    vy=random.uniform(45, 110),
                    kind="thruster",
                    life=0.45,
                    max_life=0.45,
                    size=random.uniform(4, 8),
                    color=random.choice([(0.0, 0.88, 1.0), (0.45, 0.60, 1.0), (0.72, 0.38, 1.0)]),
                )
            elif kind == "crumb":
                p = Particle(
                    x=random.uniform(-10, 10),
                    y=0.0,
                    vx=random.uniform(-60, 60),
                    vy=random.uniform(-85, -20),
                    kind="crumb",
                    life=0.75,
                    max_life=0.75,
                    size=random.uniform(3, 5.5),
                    color=random.choice([(0.0, 0.95, 1.0), (1.0, 0.85, 0.35), (0.68, 0.45, 1.0)]),
                )
            elif kind == "ring":
                p = Particle(
                    x=0.0,
                    y=self.pet_size * 0.34,
                    vx=0.0,
                    vy=0.0,
                    kind="ring",
                    life=0.55,
                    max_life=0.55,
                    size=self.pet_size * 0.22,
                    color=(0.15, 0.85, 1.0),
                )
            else:  # sparkle
                p = Particle(
                    x=px,
                    y=py,
                    vx=random.uniform(-28, 28),
                    vy=random.uniform(-45, -10),
                    kind="sparkle",
                    life=random.uniform(0.65, 1.1),
                    max_life=1.1,
                    size=random.uniform(4, 8),
                    color=random.choice([(0.25, 0.88, 1.0), (0.65, 0.45, 1.0), (0.95, 0.98, 1.0)]),
                )
            self.particles.append(p)

    # --- Interaktionen ---

    def on_click(self, now: float | None = None) -> None:
        now = now if now is not None else time.monotonic()
        self._idle_since_interaction = 0.0
        self.total_clicks += 1
        self.happiness = min(100.0, self.happiness + 1.5)

        # Rapid-Click-Check (5 Klicks in 2 Sekunden -> Dizzy / Rate Limit!)
        self._click_times = [t for t in self._click_times if now - t < 2.0]
        self._click_times.append(now)
        if len(self._click_times) >= 5:
            self._click_times.clear()
            self.trigger_dizzy()
            return

        if self.state == PetState.SLEEP:
            self.set_state(PetState.IDLE, 2.5)
            self.squash_x, self.squash_y = 1.18, 0.84
            self._play("chirp")
            self.say("Huch, ich bin wach! *gähn* ✨", 3.5)
            self.spawn_particles("sparkle", 6)
            return

        self.squash_x, self.squash_y = 1.22, 0.80
        self._play("chirp")

        roll = random.random()
        if roll < 0.28:
            self.trigger_jump(with_quip=False)
            self.say(random.choice(CLICK_QUIPS), 4.0)
        elif roll < 0.52:
            self.trigger_float(with_quip=False)
            self.say(random.choice(CLICK_QUIPS), 4.2)
        elif roll < 0.68:
            self.trigger_gravity_flip()
        else:
            self.spawn_particles("sparkle", 8)
            self.say(random.choice(CLICK_QUIPS), 4.2)

    def on_double_click(self) -> None:
        self._idle_since_interaction = 0.0
        self.happiness = min(100.0, self.happiness + 5.0)
        self.trigger_celebrate("Antigravity-Boost!! 🎉🚀")

    def on_drag_start(self) -> None:
        self._idle_since_interaction = 0.0
        self.dragging = True
        self.vx = 0.0
        self.vy = 0.0
        self.drag_vx = 0.0
        self.drag_vy = 0.0
        self.set_state(PetState.DRAG, 999.0)
        self.squash_x, self.squash_y = 0.86, 1.18
        self._play("chirp")

    def on_drag_move(self, target_x: float, target_y: float, dt: float) -> None:
        if not self.dragging:
            return
        dt = max(dt, 0.008)
        nx = max(self.min_x, min(self.max_x, target_x))
        ny = max(self.ceiling_y, min(self.floor_y, target_y))
        inst_vx = (nx - self.x) / dt
        inst_vy = (ny - self.y) / dt
        # Glätten der Wurfgeschwindigkeit
        self.drag_vx = self.drag_vx * 0.55 + inst_vx * 0.45
        self.drag_vy = self.drag_vy * 0.55 + inst_vy * 0.45
        self.x = nx
        self.y = ny
        if abs(self.drag_vx) > 25:
            self.facing = 1 if self.drag_vx > 0 else -1

    def on_drag_end(self) -> None:
        if not self.dragging:
            return
        self.dragging = False
        # Wurfgeschwindigkeit begrenzen
        self.vx = max(-950.0, min(950.0, self.drag_vx * 0.72))
        self.vy = max(-950.0, min(700.0, self.drag_vy * 0.72))
        speed = math.hypot(self.vx, self.vy)
        if speed > 220 or self.y < self.floor_y - 35:
            self.set_state(PetState.JUMP, 3.0)
            self.spawn_particles("sparkle", 7)
            if speed > 320:
                self._play("hover")
                self.say(random.choice(THROW_QUIPS), 3.0)
        else:
            self.set_state(PetState.IDLE, 2.5)

    def on_cursor_hover(self, cursor_x: float, cursor_y: float, dt: float) -> None:
        """Streicheln erkennen, wenn die Maus sanft über dem Tier hin- und herfährt."""
        if self.dragging or self.state in (PetState.SLEEP, PetState.DIZZY):
            self._last_hover_x = None
            return
        dist = math.hypot(cursor_x - self.x, cursor_y - self.y)
        if dist <= self.pet_size * 0.58:
            if self._last_hover_x is not None:
                dx = abs(cursor_x - self._last_hover_x)
                if 2.0 <= dx <= 45.0:
                    self._pet_accum += dx
                    if self._pet_accum >= 115.0:
                        self._pet_accum = 0.0
                        self.trigger_pet()
            self._last_hover_x = cursor_x
        else:
            self._last_hover_x = None
            self._pet_accum = max(0.0, self._pet_accum - dt * 60.0)

    def update_eye_target(self, cursor_x: float, cursor_y: float) -> None:
        dx = cursor_x - self.x
        dy = cursor_y - self.y
        dist = max(1.0, math.hypot(dx, dy))
        factor = min(1.0, dist / 180.0)
        self.look_x = (dx / dist) * factor
        self.look_y = (dy / dist) * factor

    # --- Aktionen / Funktionen ---

    def trigger_jump(self, with_quip: bool = True) -> None:
        self._idle_since_interaction = 0.0
        self.set_state(PetState.JUMP, 2.2)
        self.vy = -random.uniform(440.0, 580.0)
        self.vx = self.facing * random.uniform(90.0, 180.0)
        self.squash_x, self.squash_y = 0.78, 1.26
        self.spawn_particles("thruster", 10)
        self.spawn_particles("ring", 1)
        self._play("jump")
        if with_quip:
            self.say("Antigravity-Sprung! 🚀", 3.0)

    def trigger_float(self, with_quip: bool = True) -> None:
        self._idle_since_interaction = 0.0
        self.set_state(PetState.FLOAT, random.uniform(5.0, 8.0))
        self.vy = -120.0
        self.vx = random.choice([-1, 1]) * random.uniform(55.0, 105.0)
        self.facing = 1 if self.vx >= 0 else -1
        self.spawn_particles("sparkle", 8)
        self.spawn_particles("ring", 1)
        self._play("hover")
        if with_quip:
            self.say("Schwerelosigkeits-Modus aktiv! ✨", 3.8)

    def trigger_gravity_flip(self) -> None:
        self._idle_since_interaction = 0.0
        self.set_state(PetState.GRAVITY_FLIP, 5.2)
        self.vx = random.choice([-1, 1]) * random.uniform(60.0, 110.0)
        self.facing = 1 if self.vx >= 0 else -1
        self.vy = -320.0
        self.spawn_particles("sparkle", 10)
        self._play("hover")
        self.say(random.choice(FLIP_QUIPS), 4.0)

    def trigger_pet(self) -> None:
        self._idle_since_interaction = 0.0
        self.happiness = min(100.0, self.happiness + 8.0)
        self.set_state(PetState.PET, 2.0)
        self.vx = 0.0
        self.squash_x, self.squash_y = 1.14, 0.88
        self.spawn_particles("heart", 6)
        self._play("pet")
        self.say(random.choice(PET_QUIPS), 3.4)

    def trigger_feed(self) -> None:
        self._idle_since_interaction = 0.0
        self.energy = min(100.0, self.energy + 25.0)
        self.happiness = min(100.0, self.happiness + 10.0)
        self.snacks_eaten += 1
        self.set_state(PetState.EAT, 2.6)
        self.vx = 0.0
        self.spawn_particles("crumb", 10)
        self.spawn_particles("sparkle", 6)
        self._play("eat")
        self.say(random.choice(EAT_QUIPS), 3.8, force=True)

    def trigger_celebrate(self, message: str = "Geschafft!! 🎉✨") -> None:
        self._idle_since_interaction = 0.0
        self.happiness = min(100.0, self.happiness + 12.0)
        self.set_state(PetState.CELEBRATE, 3.6)
        self.vy = -360.0
        self.vx = 0.0
        self.spawn_particles("confetti", 26)
        self.spawn_particles("ring", 1)
        self._play("celebrate")
        self.say(message, 4.8, force=True)

    def trigger_scan(self, message: str) -> None:
        self._idle_since_interaction = 0.0
        self.set_state(PetState.SCAN, 3.6)
        self.vx = 0.0
        self.spawn_particles("sparkle", 8)
        self._play("hover")
        self.say(message, 6.2, force=True)

    def trigger_dizzy(self) -> None:
        self.set_state(PetState.DIZZY, 3.0)
        self.vx = 0.0
        self.squash_x, self.squash_y = 1.24, 0.78
        self.spawn_particles("sparkle", 10)
        self._play("dizzy")
        self.say(random.choice(DIZZY_QUIPS), 4.0, force=True)

    def trigger_sleep(self) -> None:
        self.set_state(PetState.SLEEP, 20.0)
        self.vx = 0.0
        self.say("Kurzes Power-Nap im Orbit… Zzz 🌙", 3.5)

    def start_timer(self, minutes: float, label: str | None = None) -> None:
        self.timer_remaining = max(1.0, minutes * 60.0)
        self.timer_label = label or f"{int(minutes)} Min Timer"
        self.timer_active = True
        self.trigger_scan(f"⏱ Timer gestartet: {self.timer_label}")

    def cancel_timer(self) -> None:
        self.timer_active = False
        self.timer_remaining = 0.0
        self.timer_label = ""
        self.say("⏱ Timer gestoppt.", 2.6, force=True)

    def timer_badge_text(self) -> str:
        if not self.timer_active or self.timer_remaining <= 0:
            return ""
        total_secs = int(math.ceil(self.timer_remaining))
        mins, secs = divmod(total_secs, 60)
        if mins >= 60:
            hrs, mins = divmod(mins, 60)
            return f"⏱ {hrs}:{mins:02d}:{secs:02d}"
        return f"⏱ {mins:02d}:{secs:02d}"

    def set_break_reminder(self, minutes: int) -> None:
        self.break_interval_secs = float(max(0, minutes) * 60)
        self.break_elapsed_secs = 0.0

    # --- Haupt-Update (60 FPS) ---

    def _choose_next_autonomous_state(self) -> None:
        # Wenn Energie sehr niedrig oder lange keine Interaktion -> Nickerchen
        if self.energy < 18.0 or (self._idle_since_interaction > 220.0 and random.random() < 0.35):
            self.set_state(PetState.SLEEP, random.uniform(10.0, 18.0))
            self.vx = 0.0
            return

        if self.zero_g_mode:
            self.set_state(PetState.FLOAT, random.uniform(5.0, 9.0))
            self.vx = random.choice([-1, 1]) * random.uniform(45.0, 100.0)
            self.vy = random.uniform(-45.0, 45.0)
            self.facing = 1 if self.vx >= 0 else -1
            return

        roll = random.random()
        if roll < 0.44:
            # Laufen entlang des Desktops
            self.set_state(PetState.WALK, random.uniform(2.8, 6.0))
            speed = random.uniform(68.0, 118.0)
            # Tendenz zur Mitte, falls am Rand
            if self.x < self.min_x + 140:
                direction = 1
            elif self.x > self.max_x - 140:
                direction = -1
            else:
                direction = random.choice([-1, 1])
            self.facing = direction
            self.vx = direction * speed
        elif roll < 0.66:
            # Idle & Umschauen
            self.set_state(PetState.IDLE, random.uniform(2.0, 4.5))
            self.vx = 0.0
        elif roll < 0.84:
            # Signatur-Antigravity-Schwebeflug!
            self.trigger_float(with_quip=False)
        elif roll < 0.94:
            # Schneller Sprint!
            self.set_state(PetState.RUN, random.uniform(1.6, 2.8))
            direction = 1 if self.x < (self.min_x + self.max_x) * 0.5 else -1
            self.facing = direction
            self.vx = direction * random.uniform(190.0, 260.0)
        else:
            # Kleiner fröhlicher Hüpfer
            self.trigger_jump(with_quip=False)

    def tick(self, dt: float, cursor_x: float | None = None, cursor_y: float | None = None) -> None:
        dt = min(max(dt, 0.001), 0.08)
        self.total_time += dt

        # Timer & Break-Reminder laufen auch wenn Tier pausiert ist
        if self.timer_active:
            self.timer_remaining -= dt
            if self.timer_remaining <= 0:
                finished_label = self.timer_label
                self.timer_active = False
                self.timer_remaining = 0.0
                self.timer_label = ""
                self.trigger_celebrate(f"⏰ {finished_label} abgelaufen!")
                self._play("alarm")
                if self.on_timer_done:
                    self.on_timer_done(finished_label)

        if self.break_interval_secs > 0:
            self.break_elapsed_secs += dt
            if self.break_elapsed_secs >= self.break_interval_secs:
                self.break_elapsed_secs = 0.0
                self.trigger_float(with_quip=False)
                self.say("💧 Pausen-Zeit! Kurz aufstehen, strecken & trinken!", 7.0, force=True)
                self._play("alarm")
                if self.on_break_reminder:
                    self.on_break_reminder()

        if self.speech_timer > 0:
            self.speech_timer = max(0.0, self.speech_timer - dt)
            if self.speech_timer == 0.0:
                self.speech_text = ""

        # Augen auf Mauszeiger ausrichten
        if cursor_x is not None and cursor_y is not None:
            self.update_eye_target(cursor_x, cursor_y)
            self.on_cursor_hover(cursor_x, cursor_y, dt)

        # Blinzeln
        self.blink_timer -= dt
        if self.blink_timer <= 0:
            self.blink_amount = min(1.0, self.blink_amount + dt * 16.0)
            if self.blink_timer < -0.14:
                self.blink_amount = 0.0
                self.blink_timer = random.uniform(2.4, 5.8)
        else:
            self.blink_amount = max(0.0, self.blink_amount - dt * 16.0)

        # Squash & Stretch sanft zurückfedern
        self.squash_x += (1.0 - self.squash_x) * min(1.0, dt * 11.0)
        self.squash_y += (1.0 - self.squash_y) * min(1.0, dt * 11.0)

        # Partikel updaten
        self._update_particles(dt)

        if self.paused:
            return

        self.state_time += dt
        self._idle_since_interaction += dt

        # Langsamer Energie-/Laune-Drift
        if self.state == PetState.SLEEP:
            self.energy = min(100.0, self.energy + dt * 3.8)
        else:
            self.energy = max(5.0, self.energy - dt * 0.05)
        self.happiness = max(20.0, self.happiness - dt * 0.015)

        # Gelegentlicher spontaner Spruch
        self._next_idle_quip -= dt
        if self._next_idle_quip <= 0:
            self._next_idle_quip = random.uniform(75.0, 140.0)
            if self.quips_enabled and not self.speech_text and self.state in (PetState.IDLE, PetState.WALK, PetState.FLOAT):
                self.say(random.choice(IDLE_QUIPS), 4.4)

        # Optional: Maus folgen (sanft hinterherlaufen oder hinschweben)
        if (
            self.follow_cursor
            and cursor_x is not None
            and cursor_y is not None
            and not self.dragging
            and self.state in (PetState.IDLE, PetState.WALK, PetState.RUN, PetState.FLOAT)
        ):
            dx = cursor_x - self.x
            if abs(dx) > self.pet_size * 0.95:
                self.facing = 1 if dx > 0 else -1
                if abs(dx) > 320:
                    self.state = PetState.RUN
                    self.vx = self.facing * 235.0
                else:
                    self.state = PetState.WALK
                    self.vx = self.facing * 125.0
            elif self.state in (PetState.WALK, PetState.RUN):
                self.state = PetState.IDLE
                self.vx = 0.0

        # Zustands-spezifische Physik & Partikel
        self._step_state_physics(dt)

    def _step_state_physics(self, dt: float) -> None:
        target_upside_down = 1.0 if self.state == PetState.GRAVITY_FLIP else 0.0
        self.upside_down += (target_upside_down - self.upside_down) * min(1.0, dt * 7.0)

        if self.dragging:
            target_tilt = max(-0.42, min(0.42, -self.drag_vx * 0.0007))
            self.tilt += (target_tilt - self.tilt) * min(1.0, dt * 14.0)
            return

        gravity = 1180.0
        self._particle_accum += dt

        if self.state in (PetState.WALK, PetState.RUN):
            self.x += self.vx * dt
            # Sanft zum Boden ziehen
            if self.y < self.floor_y:
                self.vy += gravity * dt
                self.y += self.vy * dt
                if self.y >= self.floor_y:
                    self.y = self.floor_y
                    self.vy = 0.0
            else:
                self.y = self.floor_y

            # An Bildschirmrändern umdrehen
            if self.x <= self.min_x:
                self.x = self.min_x
                self.vx = abs(self.vx)
                self.facing = 1
            elif self.x >= self.max_x:
                self.x = self.max_x
                self.vx = -abs(self.vx)
                self.facing = -1

            target_tilt = (0.14 if self.state == PetState.RUN else 0.07) * self.facing
            self.tilt += (target_tilt - self.tilt) * min(1.0, dt * 10.0)

            if self.state == PetState.RUN and self._particle_accum > 0.07:
                self._particle_accum = 0.0
                self.spawn_particles("sparkle", 1, spread_x=10, spread_y=8)

        elif self.state == PetState.FLOAT:
            # Schwereloses Gleiten über dem Desktop
            hover_floor = max(self.ceiling_y + 40.0, self.floor_y - self.pet_size * 1.35)
            hover_ceiling = self.ceiling_y + 20.0
            if self.zero_g_mode:
                # Frei im ganzen Desktop schweben
                self.x += self.vx * dt
                self.y += (self.vy + math.sin(self.total_time * 2.2) * 18.0) * dt
                if self.y < hover_ceiling:
                    self.y = hover_ceiling
                    self.vy = abs(self.vy) * 0.8 + 20.0
                elif self.y > self.floor_y - 20:
                    self.y = self.floor_y - 20
                    self.vy = -abs(self.vy) * 0.8 - 20.0
            else:
                # Elegantes Schweben etwas über der Taskleiste
                target_y = hover_floor + math.sin(self.total_time * 2.6) * 24.0
                self.y += (target_y - self.y) * min(1.0, dt * 3.5)
                self.x += self.vx * dt

            if self.x <= self.min_x:
                self.x = self.min_x
                self.vx = abs(self.vx)
                self.facing = 1
            elif self.x >= self.max_x:
                self.x = self.max_x
                self.vx = -abs(self.vx)
                self.facing = -1

            target_tilt = 0.12 * self.facing + math.sin(self.total_time * 3.0) * 0.05
            self.tilt += (target_tilt - self.tilt) * min(1.0, dt * 6.0)

            if self._particle_accum > 0.12:
                self._particle_accum = 0.0
                self.spawn_particles("thruster", 1)

        elif self.state == PetState.GRAVITY_FLIP:
            # Schwebt kopfüber an die obere Bildschirmkante!
            self.vy -= 920.0 * dt
            self.vy = max(-520.0, self.vy)
            self.x += self.vx * dt
            self.y += self.vy * dt
            if self.y <= self.ceiling_y:
                self.y = self.ceiling_y
                self.vy = 0.0
            if self.x <= self.min_x:
                self.x = self.min_x
                self.vx = abs(self.vx)
                self.facing = 1
            elif self.x >= self.max_x:
                self.x = self.max_x
                self.vx = -abs(self.vx)
                self.facing = -1
            self.tilt += (0.0 - self.tilt) * min(1.0, dt * 8.0)
            if self._particle_accum > 0.14:
                self._particle_accum = 0.0
                self.spawn_particles("sparkle", 1)

        elif self.state in (PetState.JUMP, PetState.CELEBRATE):
            g = gravity * (0.45 if self.zero_g_mode else 1.0)
            self.vy += g * dt
            self.x += self.vx * dt
            self.y += self.vy * dt

            # Wand-Abpraller beim Werfen
            if self.x <= self.min_x:
                self.x = self.min_x
                if abs(self.vx) > 260:
                    self._play("bonk")
                    self.say(random.choice(BONK_QUIPS), 2.5)
                    self.squash_x, self.squash_y = 0.76, 1.24
                self.vx = abs(self.vx) * 0.65
                self.facing = 1
            elif self.x >= self.max_x:
                self.x = self.max_x
                if abs(self.vx) > 260:
                    self._play("bonk")
                    self.say(random.choice(BONK_QUIPS), 2.5)
                    self.squash_x, self.squash_y = 0.76, 1.24
                self.vx = -abs(self.vx) * 0.65
                self.facing = -1

            if self.y <= self.ceiling_y:
                self.y = self.ceiling_y
                self.vy = abs(self.vy) * 0.55

            if self.y >= self.floor_y:
                self.y = self.floor_y
                if abs(self.vy) > 210 and self.state == PetState.JUMP:
                    self.vy = -abs(self.vy) * 0.34
                    self.vx *= 0.72
                    self.squash_x, self.squash_y = 1.26, 0.76
                    self.spawn_particles("ring", 1)
                else:
                    self.vy = 0.0
                    self.vx *= 0.65
                    if self.state == PetState.CELEBRATE and self.state_time < self.state_duration - 0.6:
                        self.vy = -290.0
                        self.spawn_particles("confetti", 6)
                    elif self.state == PetState.JUMP:
                        self.set_state(PetState.IDLE, 1.8)
                        return

            target_tilt = max(-0.35, min(0.35, self.vx * 0.0008))
            self.tilt += (target_tilt - self.tilt) * min(1.0, dt * 10.0)
            if self.vy < -80 and self._particle_accum > 0.06:
                self._particle_accum = 0.0
                self.spawn_particles("thruster", 1)

        else:
            # IDLE, PET, SLEEP, EAT, SCAN, DIZZY -> sanft am Boden halten (außer zero_g)
            self.vx *= max(0.0, 1.0 - dt * 8.0)
            if not self.zero_g_mode and self.y < self.floor_y:
                self.vy += gravity * dt
                self.y += self.vy * dt
                if self.y >= self.floor_y:
                    self.y = self.floor_y
                    self.vy = 0.0
                    self.squash_x, self.squash_y = 1.18, 0.84
            self.tilt += (0.0 - self.tilt) * min(1.0, dt * 8.0)

            if self.state == PetState.SLEEP and self._particle_accum > 1.1:
                self._particle_accum = 0.0
                self.spawn_particles("zzz", 1)
            elif self.state == PetState.EAT and self._particle_accum > 0.28:
                self._particle_accum = 0.0
                self.spawn_particles("crumb", 2)
                self.squash_x, self.squash_y = 1.12, 0.90
            elif self.state == PetState.PET and self._particle_accum > 0.32:
                self._particle_accum = 0.0
                self.spawn_particles("heart", 1)
            elif self.state == PetState.SCAN and self._particle_accum > 0.22:
                self._particle_accum = 0.0
                self.spawn_particles("sparkle", 1)

        # Nächsten Zustand wählen, wenn aktueller abgelaufen ist
        if self.state_time >= self.state_duration:
            if self.state == PetState.GRAVITY_FLIP:
                # Sanft zurückgleiten
                self.set_state(PetState.JUMP, 2.5)
                self.vy = 40.0
            else:
                self._choose_next_autonomous_state()

    def _update_particles(self, dt: float) -> None:
        alive: list[Particle] = []
        for p in self.particles:
            p.life -= dt
            if p.life <= 0:
                continue
            p.x += p.vx * dt
            p.y += p.vy * dt
            p.rotation += p.vrot * dt
            if p.kind in ("confetti", "crumb"):
                p.vy += 290.0 * dt
            elif p.kind == "ring":
                p.size += dt * 75.0
            alive.append(p)
        self.particles = alive
