<p align="center">
  <img src="assets/antigravity-pet-256.png" alt="Antigravity Desktop-Tierchen" width="160" />
</p>

<h1 align="center">Antigravity Desktop-Tierchen</h1>

<p align="center">
  Ein lebendiges, interaktives <b>Antigravity-Maskottchen</b> für Linux / XFCE (X11), gerendert mit High-DPI Cairo-Vektorgrafik bei 60 FPS.
</p>

---

## Features

- **Autonomes Verhalten & Physik:** Läuft & sprintet über deinen Desktop, schwebt im **Antigravity-Modus**, invertiert die Schwerkraft bis an die obere Bildschirmkante, folgt deinem Mauszeiger mit den Augen und macht Nickerchen.
- **Direkte Interaktion:**
  - **Linksklick:** Zufällige Reaktion (Sprung, Schwebeflug, Schwerkraft-Flip oder Spruch + Sound).
  - **Doppelklick:** Konfetti-Jubel & Raketen-Boost.
  - **5× schnelles Klicken:** Schwindel-Gag (*Rate Limit erreicht!*).
  - **Ziehen & Werfen:** Hochheben (strampelt!) und quer über den Desktop werfen inkl. Wand-Abpraller.
  - **Streicheln:** Sanft mit der Maus hin- und herfahren → schwebende Herzen & mehr Laune.
- **Rechtsklick- & System-Tray-Menü:**
  - ⚡ **Energie-Snack füttern** & **Streicheln** (mit Energie- & Laune-Status)
  - ✨ **Antigravity-Tricks:** Schwebeflug, Schwerkraft invertieren, Raketen-Sprung, Konfetti-Jubel, Power-Nap
  - 💻 **PC-Status prüfen:** RAM, CPU-Last, Temperatur, Akku (inkl. automatischer Akku-Warnung)
  - 🕒 **Uhrzeit & Datum** + Tageszeit-Begrüßung
  - ⏱ **Timer & Pomodoro:** 1 / 5 / 10 / 25 / 45 Min oder eigene Dauer mit Live-Countdown-Badge & Desktop-Benachrichtigung
  - 💧 **Pausen-Erinnerung:** alle 30 / 45 / 60 Minuten
  - 🧰 **Schnell-Werkzeuge:** Schnell-Notiz (`~/Dokumente/antigravity-notizen.txt`), Antigravity CLI (`agy`), Terminal, Screenshot-Auswahl
  - ⚙ **Einstellungen:** Größe (Klein / Mittel / Groß), Dauer-Schwerelosigkeit, Maus folgen, Sprüche, Sounds, automatisches Verstecken bei Vollbild, Autostart

## Voraussetzungen

- Linux mit X11-Compositor (getestet unter **Linux Mint / XFCE**)
- Python 3.10+ mit `python3-gi`, `python3-gi-cairo`, `gir1.2-gtk-3.0` (unter Linux Mint / Ubuntu vorinstalliert)
- Optional für Sounds & Benachrichtigungen: `paplay` / `pw-play` / `aplay`, `notify-send`, `xprop`

## Installation

```bash
git clone https://github.com/maximilianhoffmann635-cyber/antigravity-desktop-pet.git
cd antigravity-desktop-pet
bash scripts/install.sh
```

Danach startet das Tierchen automatisch beim Anmelden, über das Startmenü (**„Antigravity Desktop-Tier“**) oder direkt im Terminal:

```bash
~/.local/bin/antigravity-desktop-pet
```

Im Hintergrund starten:

```bash
~/.local/bin/antigravity-desktop-pet --detach
```

## Tests ausführen

```bash
PYTHONPATH=. python3 -m unittest discover -s tests -v
```

## Lizenz

[MIT](LICENSE)
