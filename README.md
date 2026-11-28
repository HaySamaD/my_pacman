# Pac-Man Arcade

A classic **Pac-Man** arcade game built in Python with **Pygame** and **Pydantic**, featuring procedural braided mazes with guaranteed reachability, classic ghost AI personalities powered by BFS pathfinding, adaptive display scaling with instant `F11` fullscreen, persistent Top 10 highscores, and an interactive floating Cheat Mode overlay.

---

## Overview & Key Features

- **Procedural Mazes with Reachability Guarantees:** Uses `mazegenerator` (`perfect=False`) with a connected braided fallback generator and BFS reachability checks so Pac-Man, all 4 ghosts, Pacgums, and Super-Pacgums are never isolated or stuck.
- **Classic Ghost AI (`Blinky`, `Pinky`, `Inky`, `Clyde`):** Distinct arcade targeting strategies driven by cached BFS shortest-path distance maps, including frightened mode (blue/flashing) and fast eaten-eye return to spawn.
- **Persistent Top 10 Highscores:** Validates and saves player names and scores to `highscores.json` automatically beside the executable or loaded config file.
- **Adaptive Windowing & `F11` Fullscreen:** Automatically sizes the initial resizable window to fit your monitor (`800x600` up to `1920x1080`) and supports toggling `F11` fullscreen from any screen without resetting active gameplay.
- **Low-Spec ("Potato PC") Optimized (60 FPS):** Pre-baked maze surfaces with O(1) dot erasure, cached sprite scaling, cached font surfaces, and per-board BFS distance-map caching.
- **6-Tier Dynamic Difficulty & 10-Level Progression + Endless Mode:** Choose from `Goo Goo Ga Ga`, `Training Wheels`, `Respectable`, `Sweaty`, `Nightmare`, and `Ultra-Nightmare`, scaling speeds, lives, timers, Level 10 shrinking Zone Collapse, and Endless Mode (`1.5x+` score multiplier).
- **Batch-of-4 Super-Pacgums & Bonus Power-Ups:** On enabled tiers, `4` Super-Pacgums spawn simultaneously; eating any `1` clears the remaining `3` and starts the respawn cooldown. Periodic rare orbs (`SHIELD`, `FREEZE`, `MAGNET`) grant armor, freeze ghosts for `4s`, or magnet-pull nearby pacgums for `6s`.
- **Settings Screen (`settings.json`) & Procedural Retro SFX:** Customize keybindings, Display Mode (`Windowed` / `Fullscreen`), Resolution presets, FPS Limit (`30` / `60` / `120` / `Unlimited`), Graphics Quality (`High FX` / `Low-Spec`), and synthesized retro arcade SFX (`ON/OFF` + Volume) from the Main Menu or Pause Menu.
- **Polished Arcade UI & Floating Cheat Panel:** Keyboard + mouse support across menus, pause modal, native vector/card Instructions page, live HUD status badges, floating score popups, and a hideable (`H`) Cheat Mode overlay with Ghost AI Target & Path Visualizer (`G`).

---

## Controls & Cheat Mode Hotkeys

| Input | Action |
| :--- | :--- |
| **`Arrow Keys`** or **`W A S D`** | Move Pac-Man (with cornering forgiveness) |
| **`SPACE`** or **`SHIFT`** | Dash burst (`1.85x` speed for `0.50s`) |
| **`F11`** | Toggle Fullscreen / Windowed mode on any screen |
| **`ESC`** | Pause / Resume gameplay or return to previous menu |
| **`Mouse` / `Enter` / `Space`** | Navigate and select menu buttons & cheat controls |
| **`C`** | Toggle **Cheat Mode** (`ON` / `OFF`) |
| **`H`** | Hide / Show the floating Cheat Mode panel while keeping cheats active |

### Cheat Mode Overlay Controls (when Cheat Mode is `ON`)

| Key / Button | Action |
| :--- | :--- |
| **`I`** / *Invincibility* | Toggle Invincibility (`ON` / `OFF`) |
| **`N`** / *Skip Level* | Advance immediately to the next level |
| **`P`** or **`+`** / *Score Boost* | Add `+500` bonus points |
| **`T`** / *Refill Timer* | Reset level countdown timer to `level_max_time` |
| **`V`** / *Speed Boost* | Cycle player speed (`1.0x` -> `1.5x` -> `2.0x`) with safe sub-stepped turning |
| **`G`** / *AI Paths* | Toggle Ghost AI target reticles & planned BFS path visualizer |
| **`H`** / *Hide Panel* | Hide/Show floating window (click `CHEAT ON [H:Show]` in HUD to reopen) |
| **`C`** / *Close Panel* | Disable Cheat Mode and reset Invincibility & Speed back to `1.0x` |

---

## Configuration (`config.json`)

Placing a `config.json` file alongside `pac-man.py` or the standalone `pac-man.exe` overrides the bundled defaults automatically (or pass a custom path via CLI: `python3 pac-man.py path/to/config.json`). Lines starting with `#` are ignored as comments, and invalid/missing fields fall back safely to defaults.

| Field | Description |
| :--- | :--- |
| `highscore_filename` | JSON filename used to store the Top 10 leaderboard (default: `"highscores.json"`). |
| `levels_data` | List of level configs (`width` in `14..46`, `height` in `10..22`, `pacgum` count). |
| `lives` | Starting number of lives (`>= 1`). |
| `points_per_pacgum` | Points awarded per regular Pacgum. |
| `points_per_super_pacgum` | Points awarded per corner Super-Pacgum. |
| `points_per_ghost` | Points awarded for eating a frightened ghost. |
| `seed` | Deterministic seed for Level 1 maze generation. |
| `level_max_time` | Countdown time limit per level in seconds. |

---

## Quick Start (Run from Source)

### Prerequisites
- Python **3.10+** (tested on 3.10 and 3.11)

### Using `Makefile` (Linux & Windows with GNU Make)
```bash
make install    # Install pip dependencies and local mazegenerator wheel
make run        # Run the game with config.json
make check      # Run flake8, strict mypy, and headless smoke test
make build      # Build standalone binary via pac-man.spec into release/
```

### Direct Commands (Without `make`)

**Linux / macOS:**
```bash
python3 -m pip install -r dependensices/requirements.txt
python3 -m pip install dependensices/mazegenerator-2.1.0-py3-none-any.whl
python3 pac-man.py config.json
```

**Windows (PowerShell / CMD):**
```bat
python -m pip install -r dependensices\requirements.txt
python -m pip install dependensices\mazegenerator-2.1.0-py3-none-any.whl
python pac-man.py config.json
```

---

## Building Standalone Executables

PyInstaller builds native binaries for the host OS it runs on:

- **Windows `.exe` (run on Windows):**
  ```bat
  python -m PyInstaller --clean pac-man.spec
  ```
  Output: `dist\pac-man.exe` (bundles `assets/` and default `config.json`). Place an external `config.json` beside `pac-man.exe` to customize settings; `highscores.json` is saved automatically in the same folder.

- **Linux binary (run on Linux):**
  ```bash
  python3 -m PyInstaller --clean pac-man.spec
  ```
  Output: `dist/pac-man` (or staged in `release/` via `make build`).

- **Automated Windows CI Builds:** Every push to `main` automatically builds `Pac-Man-Windows` (`pac-man.exe` + `config.json`) via [`.github/workflows/build-windows.yml`](.github/workflows/build-windows.yml).

---

## Code Evolution & Engineering Guide

Interested in how the codebase evolved from its initial hand-written architecture into the optimized, cross-platform version—including every bug fixed, performance optimization explained, and reusable engineering lessons? Read the full study guide in [`docs/CODE_EVOLUTION_AND_LESSONS.md`](docs/CODE_EVOLUTION_AND_LESSONS.md).
