"""High-DPI Cairo-Vektor-Renderer für das Antigravity Desktop-Tierchen."""

from __future__ import annotations

import math
import textwrap

import cairo

from .pet_engine import Particle, PetEngine, PetState


def _rounded_rect(ctx: cairo.Context, x: float, y: float, w: float, h: float, r: float) -> None:
    r = min(r, w * 0.5, h * 0.5)
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi * 0.5, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi * 0.5)
    ctx.arc(x + r, y + h - r, r, math.pi * 0.5, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, math.pi * 1.5)
    ctx.close_path()


def _quad_to(ctx: cairo.Context, qx: float, qy: float, x: float, y: float) -> None:
    """Konvertiert eine quadratische Bezier-Kurve in Cairos kubische curve_to."""
    x0, y0 = ctx.get_current_point()
    c1x = x0 + (2.0 / 3.0) * (qx - x0)
    c1y = y0 + (2.0 / 3.0) * (qy - y0)
    c2x = x + (2.0 / 3.0) * (qx - x)
    c2y = y + (2.0 / 3.0) * (qy - y)
    ctx.curve_to(c1x, c1y, c2x, c2y, x, y)


def _draw_four_point_star(ctx: cairo.Context, cx: float, cy: float, radius: float, rot: float = 0.0) -> None:
    ctx.save()
    ctx.translate(cx, cy)
    ctx.rotate(rot)
    inner = radius * 0.28
    ctx.move_to(0, -radius)
    _quad_to(ctx, inner * 0.5, -inner * 0.5, radius, 0)
    _quad_to(ctx, inner * 0.5, inner * 0.5, 0, radius)
    _quad_to(ctx, -inner * 0.5, inner * 0.5, -radius, 0)
    _quad_to(ctx, -inner * 0.5, -inner * 0.5, 0, -radius)
    ctx.close_path()
    ctx.restore()


def _draw_heart(ctx: cairo.Context, cx: float, cy: float, size: float) -> None:
    ctx.save()
    ctx.translate(cx, cy)
    s = size * 0.55
    ctx.move_to(0, s * 0.9)
    ctx.curve_to(-s * 1.4, s * 0.1, -s * 1.2, -s * 1.1, 0, -s * 0.35)
    ctx.curve_to(s * 1.2, -s * 1.1, s * 1.4, s * 0.1, 0, s * 0.9)
    ctx.close_path()
    ctx.restore()


def draw_antigravity_mascot(
    ctx: cairo.Context,
    cx: float,
    cy: float,
    size: float,
    state: PetState = PetState.IDLE,
    t: float = 0.0,
    facing: int = 1,
    squash_x: float = 1.0,
    squash_y: float = 1.0,
    tilt: float = 0.0,
    blink: float = 0.0,
    look_x: float = 0.0,
    look_y: float = 0.0,
    upside_down: float = 0.0,
    show_shadow: bool = True,
) -> None:
    """Zeichnet die lebendige Antigravity-Logo-Figur (geschwungener A-Bogen mit Augen, Füßchen & Orbit-Stern)."""
    s = size / 100.0  # Normierte Koordinaten in [-50, +50]

    # Lauf-/Schwebe-Bobbing
    bob_y = 0.0
    walk_phase = 0.0
    is_walking = state in (PetState.WALK, PetState.RUN)
    is_floating = state in (PetState.FLOAT, PetState.GRAVITY_FLIP)

    if state == PetState.WALK:
        walk_phase = t * 11.0
        bob_y = -abs(math.sin(walk_phase)) * 5.2 * s
    elif state == PetState.RUN:
        walk_phase = t * 17.5
        bob_y = -abs(math.sin(walk_phase)) * 7.5 * s
    elif state == PetState.FLOAT:
        bob_y = math.sin(t * 3.8) * 5.5 * s
    elif state == PetState.IDLE:
        bob_y = math.sin(t * 2.6) * 2.0 * s
    elif state == PetState.SLEEP:
        bob_y = 4.0 * s + math.sin(t * 1.5) * 1.2 * s
    elif state == PetState.PET:
        bob_y = -abs(math.sin(t * 9.0)) * 3.5 * s
    elif state == PetState.SCAN:
        bob_y = -6.0 * s + math.sin(t * 4.2) * 3.0 * s

    # Schatten / Antigravity-Glow auf dem Boden
    if show_shadow and upside_down < 0.5:
        ctx.save()
        shadow_scale = 0.72 if is_floating else 1.0
        shadow_alpha = 0.24 if is_floating else 0.30
        ctx.translate(cx, cy + 43.0 * s)
        ctx.scale(1.0 * shadow_scale, 0.26 * shadow_scale)
        rad = cairo.RadialGradient(0, 0, 2 * s, 0, 0, 34 * s)
        if is_floating or state in (PetState.SCAN, PetState.CELEBRATE):
            rad.add_color_stop_rgba(0.0, 0.0, 0.85, 1.0, shadow_alpha + 0.16)
            rad.add_color_stop_rgba(0.6, 0.40, 0.42, 1.0, shadow_alpha * 0.6)
            rad.add_color_stop_rgba(1.0, 0.40, 0.42, 1.0, 0.0)
        else:
            rad.add_color_stop_rgba(0.0, 0.05, 0.12, 0.28, shadow_alpha)
            rad.add_color_stop_rgba(0.7, 0.08, 0.18, 0.42, shadow_alpha * 0.45)
            rad.add_color_stop_rgba(1.0, 0.08, 0.18, 0.42, 0.0)
        ctx.set_source(rad)
        ctx.arc(0, 0, 34 * s, 0, math.tau)
        ctx.fill()
        ctx.restore()

    ctx.save()
    ctx.translate(cx, cy + bob_y)
    ctx.rotate(tilt + upside_down * math.pi)
    ctx.scale(squash_x, squash_y)

    # Orbit-Scan-Ring (bei SCAN / FLOAT / CELEBRATE)
    if state in (PetState.SCAN, PetState.FLOAT, PetState.CELEBRATE):
        ctx.save()
        ctx.rotate(math.sin(t * 2.0) * 0.14 - 0.16)
        ctx.scale(1.0, 0.34)
        ctx.set_line_width(2.4 * s)
        ring_grad = cairo.LinearGradient(-44 * s, 0, 44 * s, 0)
        ring_grad.add_color_stop_rgba(0.0, 0.0, 0.88, 1.0, 0.15)
        ring_grad.add_color_stop_rgba(0.5, 0.35, 0.72, 1.0, 0.75)
        ring_grad.add_color_stop_rgba(1.0, 0.68, 0.34, 1.0, 0.20)
        ctx.set_source(ring_grad)
        ctx.arc(0, 26 * s, 42 * s, 0, math.tau)
        ctx.stroke()
        ctx.restore()

    # Sanfte kosmische Aura hinter dem Antigravity-Logo
    aura = cairo.RadialGradient(0, -2 * s, 6 * s, 0, 0, 48 * s)
    aura.add_color_stop_rgba(0.0, 0.12, 0.74, 1.0, 0.28 if is_floating else 0.16)
    aura.add_color_stop_rgba(0.55, 0.52, 0.32, 0.96, 0.12)
    aura.add_color_stop_rgba(1.0, 0.52, 0.32, 0.96, 0.0)
    ctx.set_source(aura)
    ctx.arc(0, 0, 48 * s, 0, math.tau)
    ctx.fill()

    # --- Animierte Energie-Füßchen / Thruster unter den beiden A-Beinen ---
    left_foot_y = 35.5 * s
    right_foot_y = 35.5 * s
    left_foot_x = -21.0 * s
    right_foot_x = 21.0 * s

    if is_walking:
        step = math.sin(walk_phase)
        left_foot_x += step * 7.5 * s * facing
        right_foot_x -= step * 7.5 * s * facing
        left_foot_y -= max(0.0, step) * 6.5 * s
        right_foot_y -= max(0.0, -step) * 6.5 * s
    elif state == PetState.DRAG:
        kick = math.sin(t * 22.0)
        left_foot_y += kick * 5.0 * s + 3.0 * s
        right_foot_y -= kick * 5.0 * s + 3.0 * s
    elif is_floating or state == PetState.JUMP:
        # Eingezogene Thruster-Düsen + Plasmastrahl
        left_foot_y = 33.5 * s
        right_foot_y = 33.5 * s
        flame_len = (10.0 + math.sin(t * 28.0) * 3.5) * s
        for fx in (-20.0 * s, 20.0 * s):
            fgrad = cairo.LinearGradient(fx, 32 * s, fx, 34 * s + flame_len)
            fgrad.add_color_stop_rgba(0.0, 0.55, 0.96, 1.0, 0.92)
            fgrad.add_color_stop_rgba(0.6, 0.38, 0.56, 1.0, 0.65)
            fgrad.add_color_stop_rgba(1.0, 0.66, 0.30, 1.0, 0.0)
            ctx.set_source(fgrad)
            ctx.move_to(fx - 5.5 * s, 32 * s)
            _quad_to(ctx, fx, 35 * s + flame_len, fx + 5.5 * s, 32 * s)
            ctx.close_path()
            ctx.fill()

    if state != PetState.SLEEP:
        for fx, fy in ((left_foot_x, left_foot_y), (right_foot_x, right_foot_y)):
            ctx.save()
            ctx.translate(fx, fy)
            ctx.scale(1.0, 0.64)
            f_grad = cairo.RadialGradient(-1.5 * s, -2 * s, 1 * s, 0, 0, 8.5 * s)
            f_grad.add_color_stop_rgb(0.0, 0.52, 0.95, 1.0)
            f_grad.add_color_stop_rgb(0.65, 0.25, 0.52, 0.98)
            f_grad.add_color_stop_rgb(1.0, 0.36, 0.22, 0.80)
            ctx.set_source(f_grad)
            ctx.arc(0, 0, 7.6 * s, 0, math.tau)
            ctx.fill()
            ctx.restore()

    # --- Hauptkörper: Ikonische geschwungene Antigravity-"A"-Silhouette ---
    # Geschwungener futuristischer Bogen mit eleganter Spitze & innerem Antigravity-Torbogen
    def trace_antigravity_body() -> None:
        ctx.new_path()
        # Start an der weich gerundeten Spitze oben
        ctx.move_to(0, -40.5 * s)
        # Rechte Außenkurve hinunter zum rechten Standbein
        ctx.curve_to(14.5 * s, -40.5 * s, 28.5 * s, -15.0 * s, 35.5 * s, 22.0 * s)
        # Abgerundeter rechter Fuß des Logos
        ctx.curve_to(37.5 * s, 31.8 * s, 31.2 * s, 36.5 * s, 23.0 * s, 34.5 * s)
        ctx.curve_to(17.5 * s, 33.0 * s, 14.2 * s, 28.5 * s, 12.2 * s, 21.5 * s)
        # Innerer geschwungener Antigravity-Bogen (wie ein schwebender Parabelbogen)
        ctx.curve_to(7.5 * s, 6.5 * s, -7.5 * s, 6.5 * s, -12.2 * s, 21.5 * s)
        # Abgerundeter linker Fuß des Logos
        ctx.curve_to(-14.2 * s, 28.5 * s, -17.5 * s, 33.0 * s, -23.0 * s, 34.5 * s)
        ctx.curve_to(-31.2 * s, 36.5 * s, -37.5 * s, 31.8 * s, -35.5 * s, 22.0 * s)
        # Linke Außenkurve hinauf zur Spitze
        ctx.curve_to(-28.5 * s, -15.0 * s, -14.5 * s, -40.5 * s, 0, -40.5 * s)
        ctx.close_path()

    # Körper-Füllung: Signature Antigravity-Gradient (Cyan -> Electric Blue -> Cosmic Violet)
    trace_antigravity_body()
    body_grad = cairo.LinearGradient(-32 * s, -38 * s, 34 * s, 34 * s)
    body_grad.add_color_stop_rgb(0.0, 0.04, 0.86, 1.00)  # Luminous Cyan
    body_grad.add_color_stop_rgb(0.45, 0.25, 0.52, 0.98)  # Electric Blue
    body_grad.add_color_stop_rgb(0.82, 0.48, 0.30, 0.96)  # Indigo-Violet
    body_grad.add_color_stop_rgb(1.0, 0.66, 0.28, 0.95)  # Cosmic Purple
    ctx.set_source(body_grad)
    ctx.fill_preserve()

    # Subtile dunkle Außenkontur für Lesbarkeit auf hellen UND dunklen Wallpapers
    ctx.set_source_rgba(0.08, 0.12, 0.28, 0.78)
    ctx.set_line_width(2.2 * s)
    ctx.stroke()

    # Innerer Glanz-Highlight oben links (geclipped auf den Körper)
    ctx.save()
    trace_antigravity_body()
    ctx.clip()
    gloss = cairo.RadialGradient(-11 * s, -24 * s, 2 * s, -6 * s, -18 * s, 32 * s)
    gloss.add_color_stop_rgba(0.0, 1.0, 1.0, 1.0, 0.42)
    gloss.add_color_stop_rgba(0.55, 0.72, 0.96, 1.0, 0.14)
    gloss.add_color_stop_rgba(1.0, 1.0, 1.0, 1.0, 0.0)
    ctx.set_source(gloss)
    ctx.rectangle(-45 * s, -45 * s, 90 * s, 90 * s)
    ctx.fill()

    # Leuchtendes inneres Antigravity-V-Akzentband (Querstrebe-Echo)
    bar_grad = cairo.LinearGradient(-16 * s, 3 * s, 16 * s, 11 * s)
    bar_grad.add_color_stop_rgba(0.0, 0.0, 0.95, 1.0, 0.0)
    bar_grad.add_color_stop_rgba(0.5, 0.70, 0.98, 1.0, 0.48)
    bar_grad.add_color_stop_rgba(1.0, 0.78, 0.52, 1.0, 0.0)
    ctx.set_source(bar_grad)
    ctx.set_line_width(2.8 * s)
    ctx.move_to(-16 * s, 9 * s)
    _quad_to(ctx, 0, 1.5 * s, 16 * s, 9 * s)
    ctx.stroke()
    ctx.restore()

    # Schwebende kleine Energie-Kugel unter dem Bogen (Antigravity-Kern!)
    core_y = 21.5 * s + math.sin(t * 5.2) * 2.2 * s
    core_r = (5.0 if is_floating else 4.0) * s
    core_glow = cairo.RadialGradient(0, core_y, 0.5 * s, 0, core_y, core_r * 2.3)
    core_glow.add_color_stop_rgba(0.0, 1.0, 1.0, 1.0, 0.95)
    core_glow.add_color_stop_rgba(0.45, 0.15, 0.92, 1.0, 0.72)
    core_glow.add_color_stop_rgba(1.0, 0.55, 0.35, 1.0, 0.0)
    ctx.set_source(core_glow)
    ctx.arc(0, core_y, core_r * 2.3, 0, math.tau)
    ctx.fill()

    # --- Gesicht (Visier + ausdrucksstarke Augen + Mund) ---
    face_offset_x = facing * 2.2 * s + look_x * 2.0 * s
    face_y = -11.5 * s + look_y * 1.4 * s

    # Sanftes dunkles Kosmos-Visier im oberen A-Körper
    ctx.save()
    ctx.translate(face_offset_x * 0.45, face_y)
    _rounded_rect(ctx, -16.5 * s, -9.8 * s, 33.0 * s, 18.2 * s, 9.0 * s)
    visor_grad = cairo.LinearGradient(0, -10 * s, 0, 9 * s)
    visor_grad.add_color_stop_rgba(0.0, 0.06, 0.09, 0.22, 0.88)
    visor_grad.add_color_stop_rgba(1.0, 0.10, 0.16, 0.34, 0.82)
    ctx.set_source(visor_grad)
    ctx.fill_preserve()
    ctx.set_source_rgba(0.35, 0.90, 1.0, 0.55)
    ctx.set_line_width(1.25 * s)
    ctx.stroke()

    # Rosige Wangen bei Freude / Streicheln / Essen
    if state in (PetState.PET, PetState.CELEBRATE, PetState.EAT):
        for bx in (-11.0 * s, 11.0 * s):
            ctx.set_source_rgba(1.0, 0.42, 0.68, 0.42)
            ctx.arc(bx, 3.6 * s, 3.0 * s, 0, math.tau)
            ctx.fill()

    # Augen
    eye_dx = 6.8 * s
    eye_y = -1.2 * s
    pupil_ox = look_x * 1.7 * s
    pupil_oy = look_y * 1.3 * s

    for side in (-1, 1):
        ex = side * eye_dx + pupil_ox * 0.45
        ey = eye_y + pupil_oy * 0.45

        if state == PetState.SLEEP:
            # Schlafende geschlossene Augen (- -)
            ctx.set_source_rgb(0.62, 0.86, 1.0)
            ctx.set_line_width(2.1 * s)
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            ctx.move_to(ex - 3.6 * s, ey + 0.5 * s)
            _quad_to(ctx, ex, ey + 2.6 * s, ex + 3.6 * s, ey + 0.5 * s)
            ctx.stroke()

        elif state == PetState.PET:
            # Glückliche Bögen (^ ^)
            ctx.set_source_rgb(0.45, 0.98, 1.0)
            ctx.set_line_width(2.3 * s)
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            ctx.move_to(ex - 3.6 * s, ey + 1.5 * s)
            _quad_to(ctx, ex, ey - 3.5 * s, ex + 3.6 * s, ey + 1.5 * s)
            ctx.stroke()

        elif state == PetState.CELEBRATE:
            # Funkelnde Sternen-Augen (★ ★)
            ctx.set_source_rgb(1.0, 0.92, 0.35)
            _draw_four_point_star(ctx, ex, ey, 4.8 * s, rot=t * 3.5 * side)
            ctx.fill()

        elif state == PetState.DIZZY:
            # Schwindelige Spiralen (@ @)
            ctx.set_source_rgb(0.85, 0.65, 1.0)
            ctx.set_line_width(1.7 * s)
            ctx.save()
            ctx.translate(ex, ey)
            ctx.rotate(t * 9.0 * side)
            for k in range(16):
                ang = k * 0.55
                rr = (k / 16.0) * 4.2 * s
                px, py = math.cos(ang) * rr, math.sin(ang) * rr
                if k == 0:
                    ctx.move_to(px, py)
                else:
                    ctx.line_to(px, py)
            ctx.stroke()
            ctx.restore()

        elif state == PetState.DRAG:
            # Überraschte große O-Augen
            ctx.set_source_rgb(0.55, 0.97, 1.0)
            ctx.arc(ex, ey, 4.2 * s, 0, math.tau)
            ctx.fill()
            ctx.set_source_rgb(0.05, 0.08, 0.20)
            ctx.arc(ex + pupil_ox * 0.4, ey + pupil_oy * 0.4, 1.6 * s, 0, math.tau)
            ctx.fill()

        else:
            # Standard leuchtende Augen mit sanftem Blinzeln
            open_h = max(0.14, 1.0 - blink)
            ctx.save()
            ctx.translate(ex, ey)
            ctx.scale(1.0, open_h)
            # Leuchtende Iris
            eye_glow = cairo.RadialGradient(0, -1 * s, 0.5 * s, 0, 0, 4.6 * s)
            eye_glow.add_color_stop_rgb(0.0, 0.96, 1.0, 1.0)
            eye_glow.add_color_stop_rgb(0.6, 0.28, 0.92, 1.0)
            eye_glow.add_color_stop_rgb(1.0, 0.16, 0.62, 1.0)
            ctx.set_source(eye_glow)
            ctx.arc(0, 0, 3.8 * s, 0, math.tau)
            ctx.fill()
            # Pupille & Lichtreflex
            ctx.set_source_rgba(0.06, 0.12, 0.28, 0.85)
            ctx.arc(pupil_ox * 0.45, pupil_oy * 0.45, 1.55 * s, 0, math.tau)
            ctx.fill()
            ctx.set_source_rgba(1.0, 1.0, 1.0, 0.95)
            ctx.arc(-1.1 * s, -1.2 * s, 1.05 * s, 0, math.tau)
            ctx.fill()
            ctx.restore()

    # Mund (klein & niedlich)
    ctx.set_source_rgba(0.60, 0.96, 1.0, 0.92)
    ctx.set_line_width(1.6 * s)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    if state == PetState.EAT:
        # Mampfender Mund
        mouth_open = 1.4 + abs(math.sin(t * 14.0)) * 2.4
        ctx.arc(0, 4.4 * s, mouth_open * s, 0, math.tau)
        ctx.fill()
    elif state == PetState.DRAG:
        ctx.arc(0, 4.6 * s, 2.0 * s, 0, math.tau)
        ctx.stroke()
    elif state == PetState.DIZZY:
        ctx.move_to(-3.2 * s, 4.8 * s)
        ctx.curve_to(-1.0 * s, 3.0 * s, 1.0 * s, 6.4 * s, 3.2 * s, 4.4 * s)
        ctx.stroke()
    elif state != PetState.SLEEP:
        # Freundliches Lächeln
        ctx.move_to(-3.2 * s, 3.8 * s)
        _quad_to(ctx, 0, 6.6 * s, 3.2 * s, 3.8 * s)
        ctx.stroke()

    ctx.restore()  # Ende Visier

    # --- Orbitierender 4-Zack Antigravity-Sparkle-Stern (wie ein kleiner Mond) ---
    orbit_ang = t * 1.9
    star_x = math.cos(orbit_ang) * 41.0 * s
    star_y = -18.0 * s + math.sin(orbit_ang) * 11.0 * s
    star_scale = 0.78 + 0.25 * math.sin(orbit_ang)
    ctx.save()
    star_grad = cairo.RadialGradient(star_x, star_y, 0.5 * s, star_x, star_y, 9.5 * s * star_scale)
    star_grad.add_color_stop_rgba(0.0, 1.0, 1.0, 1.0, 1.0)
    star_grad.add_color_stop_rgba(0.45, 0.30, 0.92, 1.0, 0.92)
    star_grad.add_color_stop_rgba(1.0, 0.65, 0.35, 1.0, 0.0)
    ctx.set_source(star_grad)
    _draw_four_point_star(ctx, star_x, star_y, 7.2 * s * star_scale, rot=t * 1.4)
    ctx.fill()
    ctx.restore()

    ctx.restore()  # Ende Mascot-Transform


def draw_particles(ctx: cairo.Context, origin_x: float, origin_y: float, particles: list[Particle]) -> None:
    for p in particles:
        alpha = max(0.0, min(1.0, p.life / max(p.max_life, 1e-5)))
        px = origin_x + p.x
        py = origin_y + p.y
        r, g, b = p.color

        ctx.save()
        if p.kind == "heart":
            ctx.set_source_rgba(r, g, b, alpha)
            _draw_heart(ctx, px, py, p.size * (0.7 + 0.3 * alpha))
            ctx.fill()
        elif p.kind == "sparkle":
            ctx.set_source_rgba(r, g, b, alpha)
            _draw_four_point_star(ctx, px, py, p.size * alpha, rot=p.life * 4.0)
            ctx.fill()
        elif p.kind == "confetti":
            ctx.translate(px, py)
            ctx.rotate(p.rotation)
            ctx.set_source_rgba(r, g, b, alpha)
            ctx.rectangle(-p.size * 0.5, -p.size * 0.28, p.size, p.size * 0.56)
            ctx.fill()
        elif p.kind == "zzz":
            ctx.set_source_rgba(r, g, b, alpha)
            ctx.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            ctx.set_font_size(p.size)
            ctx.move_to(px, py)
            ctx.show_text("Z")
        elif p.kind == "ring":
            ctx.translate(px, py)
            ctx.scale(1.0, 0.32)
            ctx.set_source_rgba(r, g, b, alpha * 0.75)
            ctx.set_line_width(2.2)
            ctx.arc(0, 0, p.size, 0, math.tau)
            ctx.stroke()
        else:  # thruster / crumb
            ctx.set_source_rgba(r, g, b, alpha)
            ctx.arc(px, py, max(1.0, p.size * alpha * 0.6), 0, math.tau)
            ctx.fill()
        ctx.restore()


def draw_speech_bubble(
    ctx: cairo.Context,
    anchor_x: float,
    anchor_y: float,
    canvas_w: float,
    text: str,
    alpha: float = 1.0,
) -> tuple[float, float, float, float]:
    """Zeichnet eine schicke dunkle Glas-Sprechblase oberhalb des Tierchens."""
    lines = textwrap.wrap(text, width=28) or [text]
    lines = lines[:3]

    ctx.save()
    ctx.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(12.5)

    line_h = 17.5
    max_w = 0.0
    for ln in lines:
        ext = ctx.text_extents(ln)
        max_w = max(max_w, ext.width)

    pad_x = 13.0
    pad_y = 9.0
    bw = max(72.0, min(canvas_w - 16.0, max_w + pad_x * 2.0))
    bh = len(lines) * line_h + pad_y * 2.0

    bx = max(8.0, min(canvas_w - bw - 8.0, anchor_x - bw * 0.5))
    by = max(6.0, anchor_y - bh - 12.0)

    # Hintergrund mit leichtem Schatten
    _rounded_rect(ctx, bx + 1.5, by + 2.5, bw, bh, 12.0)
    ctx.set_source_rgba(0.0, 0.0, 0.0, 0.28 * alpha)
    ctx.fill()

    _rounded_rect(ctx, bx, by, bw, bh, 12.0)
    bg = cairo.LinearGradient(bx, by, bx + bw, by + bh)
    bg.add_color_stop_rgba(0.0, 0.07, 0.10, 0.20, 0.93 * alpha)
    bg.add_color_stop_rgba(1.0, 0.12, 0.11, 0.26, 0.93 * alpha)
    ctx.set_source(bg)
    ctx.fill_preserve()

    border = cairo.LinearGradient(bx, by, bx + bw, by)
    border.add_color_stop_rgba(0.0, 0.06, 0.86, 1.0, 0.85 * alpha)
    border.add_color_stop_rgba(1.0, 0.65, 0.34, 1.0, 0.85 * alpha)
    ctx.set_source(border)
    ctx.set_line_width(1.6)
    ctx.stroke()

    # Kleiner Zeiger-Pfeil nach unten zum Tierchen
    tail_x = max(bx + 16.0, min(bx + bw - 16.0, anchor_x))
    ctx.move_to(tail_x - 6.0, by + bh - 1.0)
    ctx.line_to(tail_x, by + bh + 7.5)
    ctx.line_to(tail_x + 6.0, by + bh - 1.0)
    ctx.close_path()
    ctx.set_source_rgba(0.09, 0.11, 0.23, 0.93 * alpha)
    ctx.fill()

    # Text
    ctx.set_source_rgba(0.95, 0.98, 1.0, alpha)
    for idx, ln in enumerate(lines):
        ty = by + pad_y + (idx + 1) * line_h - 4.0
        ctx.move_to(bx + pad_x, ty)
        ctx.show_text(ln)

    ctx.restore()
    return (bx, by, bw, bh + 8.0)


def draw_timer_pill(
    ctx: cairo.Context,
    cx: float,
    top_y: float,
    text: str,
) -> tuple[float, float, float, float]:
    ctx.save()
    ctx.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(11.5)
    ext = ctx.text_extents(text)
    pw = ext.width + 18.0
    ph = 22.0
    px = cx - pw * 0.5
    py = top_y

    _rounded_rect(ctx, px, py, pw, ph, 11.0)
    ctx.set_source_rgba(0.06, 0.11, 0.22, 0.88)
    ctx.fill_preserve()
    ctx.set_source_rgba(0.10, 0.85, 1.0, 0.85)
    ctx.set_line_width(1.3)
    ctx.stroke()

    ctx.set_source_rgb(0.86, 0.97, 1.0)
    ctx.move_to(px + 9.0, py + 15.0)
    ctx.show_text(text)
    ctx.restore()
    return (px, py, pw, ph)


def render_scene(
    ctx: cairo.Context,
    engine: PetEngine,
    win_w: int,
    win_h: int,
    mascot_cx: float,
    mascot_cy: float,
) -> None:
    """Rendert die komplette transparente Overlay-Szene in den Cairo-Kontext."""
    # Transparenter Hintergrund
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_CLEAR)
    ctx.paint()
    ctx.restore()

    # Partikel hinter / um das Mascot
    draw_particles(ctx, mascot_cx, mascot_cy, engine.particles)

    # Mascot
    draw_antigravity_mascot(
        ctx=ctx,
        cx=mascot_cx,
        cy=mascot_cy,
        size=float(engine.pet_size),
        state=engine.state,
        t=engine.total_time,
        facing=engine.facing,
        squash_x=engine.squash_x,
        squash_y=engine.squash_y,
        tilt=engine.tilt,
        blink=engine.blink_amount,
        look_x=engine.look_x,
        look_y=engine.look_y,
        upside_down=engine.upside_down,
    )

    # Timer-Anzeige (falls aktiv)
    badge = engine.timer_badge_text()
    if badge:
        pill_y = mascot_cy + engine.pet_size * 0.44
        if pill_y + 24 > win_h:
            pill_y = mascot_cy - engine.pet_size * 0.56 - 24
        draw_timer_pill(ctx, mascot_cx, pill_y, badge)

    # Sprechblase
    if engine.speech_text and engine.speech_timer > 0:
        alpha = min(1.0, engine.speech_timer * 2.2)
        anchor_y = mascot_cy - engine.pet_size * 0.48
        draw_speech_bubble(ctx, mascot_cx, anchor_y, float(win_w), engine.speech_text, alpha)
