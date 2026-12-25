"""Persistente Einstellungen für das Antigravity Desktop-Tierchen."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

CONFIG_DIR = Path.home() / ".config" / "antigravity-desktop-pet"
CONFIG_FILE = CONFIG_DIR / "config.json"
AUTOSTART_DIR = Path.home() / ".config" / "autostart"
AUTOSTART_FILE = AUTOSTART_DIR / "antigravity-desktop-pet.desktop"
NOTES_FILE = Path.home() / "Dokumente" / "antigravity-notizen.txt"

SIZE_PRESETS = {
    "klein": 84,
    "mittel": 112,
    "gross": 148,
}


@dataclass
class PetConfig:
    size: str = "mittel"
    sound_enabled: bool = True
    quips_enabled: bool = True
    follow_cursor: bool = False
    zero_g_mode: bool = False
    hide_on_fullscreen: bool = True
    break_reminder_minutes: int = 0  # 0 = aus, sonst 30/45/60
    autostart: bool = True
    energy: float = 92.0
    happiness: float = 95.0
    snacks_eaten: int = 0
    total_clicks: int = 0

    @property
    def pixel_size(self) -> int:
        return SIZE_PRESETS.get(self.size, 112)


def load_config(path: Path = CONFIG_FILE) -> PetConfig:
    cfg = PetConfig()
    try:
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                for key, val in data.items():
                    if hasattr(cfg, key):
                        setattr(cfg, key, val)
    except Exception:
        pass
    cfg.energy = max(0.0, min(100.0, float(cfg.energy)))
    cfg.happiness = max(0.0, min(100.0, float(cfg.happiness)))
    if cfg.size not in SIZE_PRESETS:
        cfg.size = "mittel"
    return cfg


def save_config(cfg: PetConfig, path: Path = CONFIG_FILE) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(asdict(cfg), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        os.replace(tmp, path)
    except Exception:
        pass


def desktop_entry_text(exec_path: str, icon_path: str) -> str:
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Antigravity Desktop-Tier\n"
        "GenericName=Antigravity Desktop Pet\n"
        "Comment=Interaktives Antigravity-Maskottchen für deinen Desktop\n"
        f"Exec={exec_path}\n"
        f"Icon={icon_path}\n"
        "Terminal=false\n"
        "Categories=Utility;Amusement;\n"
        "StartupNotify=false\n"
        "X-GNOME-Autostart-enabled=true\n"
    )


def set_autostart(enabled: bool, exec_path: str, icon_path: str) -> bool:
    try:
        if enabled:
            AUTOSTART_DIR.mkdir(parents=True, exist_ok=True)
            AUTOSTART_FILE.write_text(
                desktop_entry_text(exec_path, icon_path),
                encoding="utf-8",
            )
        else:
            if AUTOSTART_FILE.exists():
                AUTOSTART_FILE.unlink()
        return True
    except Exception:
        return False
