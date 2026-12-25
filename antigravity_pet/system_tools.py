"""Systeminfos, Vollbild-Erkennung, Desktop-Benachrichtigungen & Schnell-Aktionen."""

from __future__ import annotations

import datetime
import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass
class SystemStats:
    ram_used_gb: float
    ram_total_gb: float
    ram_percent: int
    load_1m: float
    cpu_count: int
    temp_c: int | None
    battery_percent: int | None
    battery_charging: bool
    uptime_hours: float


def read_system_stats() -> SystemStats:
    # RAM aus /proc/meminfo
    mem_total_kb = 0
    mem_avail_kb = 0
    try:
        for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
            if line.startswith("MemTotal:"):
                mem_total_kb = int(line.split()[1])
            elif line.startswith("MemAvailable:"):
                mem_avail_kb = int(line.split()[1])
    except Exception:
        pass

    ram_total_gb = mem_total_kb / (1024 * 1024) if mem_total_kb else 0.0
    ram_used_gb = max(0.0, (mem_total_kb - mem_avail_kb) / (1024 * 1024)) if mem_total_kb else 0.0
    ram_percent = int(round((ram_used_gb / ram_total_gb) * 100)) if ram_total_gb > 0 else 0

    # CPU Load
    try:
        load_1m = os.getloadavg()[0]
    except Exception:
        load_1m = 0.0
    cpu_count = os.cpu_count() or 1

    # Temperatur
    temp_c: int | None = None
    try:
        for zone in sorted(Path("/sys/class/thermal").glob("thermal_zone*/temp")):
            raw = int(zone.read_text(encoding="utf-8").strip())
            if raw > 1000:
                val = raw // 1000
                if 10 <= val <= 125:
                    temp_c = val
                    break
    except Exception:
        pass

    # Akku
    battery_percent: int | None = None
    battery_charging = False
    try:
        ps_root = Path("/sys/class/power_supply")
        if ps_root.exists():
            for dev in sorted(ps_root.iterdir()):
                cap_file = dev / "capacity"
                type_file = dev / "type"
                if cap_file.exists() and type_file.exists():
                    if type_file.read_text(encoding="utf-8").strip().lower() == "battery":
                        battery_percent = int(cap_file.read_text(encoding="utf-8").strip())
                        status_file = dev / "status"
                        if status_file.exists():
                            st = status_file.read_text(encoding="utf-8").strip().lower()
                            battery_charging = st in ("charging", "full")
                        break
    except Exception:
        pass

    # Uptime
    uptime_hours = 0.0
    try:
        uptime_secs = float(Path("/proc/uptime").read_text(encoding="utf-8").split()[0])
        uptime_hours = uptime_secs / 3600.0
    except Exception:
        pass

    return SystemStats(
        ram_used_gb=ram_used_gb,
        ram_total_gb=ram_total_gb,
        ram_percent=ram_percent,
        load_1m=load_1m,
        cpu_count=cpu_count,
        temp_c=temp_c,
        battery_percent=battery_percent,
        battery_charging=battery_charging,
        uptime_hours=uptime_hours,
    )


def format_stats_quip(stats: SystemStats) -> str:
    parts = [
        f"RAM {stats.ram_used_gb:.1f}/{stats.ram_total_gb:.0f} GB ({stats.ram_percent}%)",
        f"Last {stats.load_1m:.2f}",
    ]
    if stats.temp_c is not None:
        parts.append(f"{stats.temp_c}°C")
    if stats.battery_percent is not None:
        icon = "⚡" if stats.battery_charging else "🔋"
        parts.append(f"{icon}{stats.battery_percent}%")
    return " · ".join(parts)


def time_greeting(now: datetime.datetime | None = None) -> str:
    now = now or datetime.datetime.now()
    h = now.hour
    if 5 <= h < 11:
        return "Guten Morgen! Antigravity-Schub aktiviert! ☀️"
    if 11 <= h < 14:
        return "Mahlzeit! Bereit für leichte Schwerelosigkeit? 🚀"
    if 14 <= h < 18:
        return "Hey! Antigravity meldet sich zum Dienst! ✨"
    if 18 <= h < 22:
        return "Guten Abend! Noch ein entspanntes Projekt? 🌌"
    return "Nachteule erkannt! Ich leuchte dir den Weg. 🌙"


def format_clock_quip(now: datetime.datetime | None = None) -> str:
    now = now or datetime.datetime.now()
    weekdays = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
    wd = weekdays[now.weekday()]
    return f"🕒 {now:%H:%M} Uhr · {wd}, {now:%d.%m.%Y}"


def send_notification(title: str, body: str, icon: str | None = None) -> None:
    cmd = shutil.which("notify-send")
    if not cmd:
        return
    args = [cmd, "-a", "Antigravity Desktop-Tier"]
    if icon and Path(icon).exists():
        args.extend(["-i", icon])
    args.extend([title, body])
    try:
        subprocess.Popen(
            args,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except Exception:
        pass


def is_active_window_fullscreen() -> bool:
    """Prüft unter X11 (XFCE), ob das aktive Fenster im Vollbildmodus ist."""
    xprop = shutil.which("xprop")
    if not xprop or not os.environ.get("DISPLAY"):
        return False
    try:
        root_out = subprocess.check_output(
            [xprop, "-root", "_NET_ACTIVE_WINDOW"],
            stderr=subprocess.DEVNULL,
            timeout=0.5,
            text=True,
        )
        m = re.search(r"0x[0-9a-fA-F]+", root_out)
        if not m or m.group(0) == "0x0":
            return False
        win_id = m.group(0)
        win_out = subprocess.check_output(
            [xprop, "-id", win_id, "_NET_WM_STATE"],
            stderr=subprocess.DEVNULL,
            timeout=0.5,
            text=True,
        )
        return "_NET_WM_STATE_FULLSCREEN" in win_out
    except Exception:
        return False


def launch_detached(cmd: list[str]) -> bool:
    try:
        subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        return True
    except Exception:
        return False


def open_terminal(command: str | None = None) -> bool:
    for term in ("xfce4-terminal", "gnome-terminal", "konsole", "x-terminal-emulator"):
        exe = shutil.which(term)
        if not exe:
            continue
        if command:
            if term == "xfce4-terminal":
                return launch_detached([exe, "--hold", "-e", command])
            return launch_detached([exe, "-e", command])
        return launch_detached([exe])
    return False


def open_antigravity_cli() -> bool:
    agy = shutil.which("agy") or str(Path.home() / ".local" / "bin" / "agy")
    exe = shutil.which("xfce4-terminal")
    if exe and Path(agy).exists():
        # Startet eine interaktive Shell mit agy
        return launch_detached([exe, "-T", "Antigravity CLI", "-e", f"bash -lc '{agy}; exec bash'"])
    return open_terminal(agy if Path(agy).exists() else None)


def take_screenshot() -> bool:
    for tool, args in (
        ("xfce4-screenshooter", ["-r"]),
        ("gnome-screenshot", ["-a"]),
        ("flameshot", ["gui"]),
    ):
        exe = shutil.which(tool)
        if exe:
            return launch_detached([exe, *args])
    return False
