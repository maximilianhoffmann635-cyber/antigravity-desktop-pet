#!/usr/bin/env python3
"""Generiert hochauflösende PNG-Icons aus dem Antigravity-Maskottchen-Renderer."""

from __future__ import annotations

import sys
from pathlib import Path

import cairo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from antigravity_pet.pet_engine import PetState
from antigravity_pet.renderer import draw_antigravity_mascot


def generate_icons(out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    created: list[Path] = []
    for px in (64, 128, 256):
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, px, px)
        ctx = cairo.Context(surface)
        ctx.set_operator(cairo.OPERATOR_CLEAR)
        ctx.paint()
        ctx.set_operator(cairo.OPERATOR_OVER)

        draw_antigravity_mascot(
            ctx=ctx,
            cx=px * 0.5,
            cy=px * 0.52,
            size=px * 0.88,
            state=PetState.IDLE,
            t=0.45,
            facing=1,
            show_shadow=False,
        )
        out_path = out_dir / f"antigravity-pet-{px}.png"
        surface.write_to_png(str(out_path))
        created.append(out_path)
    return created


if __name__ == "__main__":
    paths = generate_icons(ROOT / "assets")
    for p in paths:
        print("Erzeugt:", p)
