# Code Evolution & Engineering Lessons

This guide documents the complete evolution of the **Pac-Man Arcade** project—comparing the original hand-written codebase (`HEAD~1`) against the upgraded, cross-platform, 60 FPS version. Every issue, fix, and optimization below is grounded directly in the actual modules (`pac-man.py`, `src/d1_helpers` through `src/d6_game_loop`, `pac-man.spec`, and `Makefile`).

---

## 1. What Worked Well in Your Original Architecture

Before diving into bugs and upgrades, several architectural decisions in your original design were strong and worth keeping as the foundation:

1. **Layered `d1`–`d6` Modularity:** Separating helpers (`d1_helpers`), data contracts (`d2_classes`), config parsing (`d3_parsing_config_file`), persistence (`d4_parsing_highscores`), display/gameplay (`d5_display`), and event orchestration (`d6_game_loop`) kept responsibilities clear and prevented circular-dependency spaghetti.
2. **Defensive Pydantic Validation (`src/d2_classes/m2_pydantic_classes.py`):** Using `@model_validator(mode="before")` on `Level`, `Config`, and `NameScore` so corrupted or out-of-range JSON fields fall back to safe defaults instead of crashing was a great reliability choice.
3. **Classic Ghost Targeting + BFS (`m2_bfs.py`, `m5_ghost.py`):** Implementing Blinky (direct), Pinky (+4 ahead), Inky (flanking vector via Blinky), and Clyde (flee when BFS distance <= 8) with intersection-only choices and no 180-degree reversals produced authentic Pac-Man gameplay.
4. **Pre-Baking Walls (`Renderer.bake_walls`):** Recognizing early that static maze walls do not change mid-level and drawing them onto a dedicated `maze_surface` once per level was the right architectural instinct—we only needed to swap out the slow pixel loop inside it.
5. **The `Gameplay` Facade (`m8_gameplay.py`):** Wrapping `MazeBoard`, `Bfs`, `PlayerController`, `GhostController`, `Renderer`, and `CheatController` behind one `Gameplay` class kept `GameLoop` clean.

---

## 2. Every Bug & Edge Case Found in Your Original Code

### A. Cross-Platform Paths, Packaging & Entry Point

#### Bug A1: Mandatory CLI argument broke double-click & IDE runs
- **File & Function:** `pac-man.py` -> `main()`
- **What Happened & Why It Failed:** `if len(sys.argv) != 2: raise Exception(...)` crashed immediately whenever a user double-clicked the script, launched an `.exe` from Windows Explorer, or ran `python3 pac-man.py` without arguments.
- **Before vs. After:**
```python
# Before (pac-man.py)
if len(sys.argv) != 2:
    raise Exception("Usage: python3 pac-man.py <config_file>.json")
config: Config = Parser(sys.argv[1]).conf_obj

# After (pac-man.py + src/d1_helpers/m4_paths.py)
cli_arg: Optional[str] = sys.argv[1] if len(sys.argv) == 2 else None
config_path: Optional[Path] = resolve_config_path(cli_arg)
config = Parser(str(config_path)).conf_obj if config_path else Parser(None).conf_obj
```
- **Solution & Why:** Added optional CLI handling plus `resolve_config_path(None)` which searches next to the executable/script, current working directory, and bundled PyInstaller data (`_MEIPASS`), falling back cleanly to `DEFAULT_CONFIG` via `Parser(None)`. Double-clicking never fails even if `config.json` is deleted.

#### Bug A2: Hardcoded relative paths broke outside repo root & in PyInstaller `.exe`
- **File & Function:** `Renderer.load_img()` (`m6_renderer.py`), `GameLoop.__init__()` (`m7_game_loop.py`), `HigherScore.__init__()` (`m1_highscores_system.py`), and `pac-man.spec` (`datas=[]`)
- **What Happened & Why It Failed:** Loading `"assets/..."` and `"highscores.json"` relative to CWD fails if launched from another directory (e.g., `python3 /path/to/pac-man.py` or a desktop shortcut whose CWD is `C:\Windows\System32`). Worse, PyInstaller `--onefile` extracts bundled assets into a temporary read-only folder (`sys._MEIPASS`), while writable files (`highscores.json`) must live beside `sys.executable`. And `pac-man.spec` had `datas=[]`, so assets were not bundled at all.
- **Before vs. After:**
```python
# Before (m6_renderer.py)
return pygame.image.load(os.path.join(*parts)).convert_alpha()

# After (src/d1_helpers/m4_paths.py + m6_renderer.py)
path = resolve_asset_path(*parts)  # checks _MEIPASS -> app_dir -> cwd
```
- **Solution & Why:** Created [m4_paths.py](file:///home/aryahi/goinfre/docker/tmp/pac-man/src/d1_helpers/m4_paths.py) to separate **read-only bundled resources** (`get_bundle_dir()`) from **writable user storage** (`get_app_dir()` / `resolve_highscore_path()`), and updated [pac-man.spec](file:///home/aryahi/goinfre/docker/tmp/pac-man/pac-man.spec) to bundle `('assets', 'assets')` and `('config.json', '.')`.

#### Bug A3: Windows backslash path comparison bug
- **File & Function:** `Parser.str_to_dict()` (`src/d3_parsing_config_file/m1_config_parser.py`)
- **What Happened & Why It Failed:** Checking `self.config_path.split("/")[-1]` to prevent `highscore_filename` from overwriting the config file failed on Windows where paths use `\` (`C:\games\pac-man\config.json` returned the full string instead of `"config.json"`).
- **Before vs. After:**
```python
# Before
if conf_dic.get("highscore_filename", None) == self.config_path.split("/")[-1]:

# After
cfg_name = os.path.basename(self.config_path) if self.config_path else ""
if isinstance(hs_name, str) and os.path.basename(hs_name) == cfg_name:
```
- **Solution & Why:** `os.path.basename()` handles `/` on POSIX and `\` on Windows natively. Never manually split filesystem paths on `"/"`.

#### Bug A4: Implicit platform encoding & missing parent folder on save
- **File & Function:** `Helper.read_config_file()`, `Helper.read_highscore_file()` (`m2_helpers_read.py`), `HigherScore.save_top_10_scores()` (`m1_highscores_system.py`)
- **What Happened & Why It Failed:** On Windows, `open(path, "r")` defaults to `cp1252` rather than `utf-8`, risking `UnicodeDecodeError`. Additionally, `save_top_10_scores()` crashed if `highscores_path` pointed inside a subfolder that did not exist yet or a read-only location.
- **Solution & Why:** Explicitly passed `encoding="utf-8"` on every `open()`, created missing parent directories with `os.makedirs(parent, exist_ok=True)`, and caught `OSError` gracefully with a warning instead of crashing on exit.

---

### B. Game Loop, State Transitions & Timers

#### Bug B1: Timer & life-decrement conflict (violating Single Source of Truth)
- **File & Function:** `PlayEvent.run_event()` (`src/d6_game_loop/m4_play_events.py`) vs. `Gameplay.update_and_render()` (`m8_gameplay.py`)
- **What Happened & Why It Failed:** `Gameplay.update_and_render()` decremented `lives` and reset `time_left` when `time_left <= 0`. Meanwhile, `PlayEvent.run_event()` *also* ran on every `KEYDOWN` during `PLAY` and checked `if self.game_state.time_left <= 0: self.game_state.lives -= 1`, bypassing `CheatController.invinc_mode` and risking double life loss. It also checked `level > nbr_levels`, which could trigger an `IndexError` before `Gameplay.advance_level()` caught it.
- **Before vs. After:**
```python
# Before (m4_play_events.py)
if event.key == pygame.K_ESCAPE:
    self.game_state.status = "PAUSE"
if self.game_state.time_left <= 0:
    self.game_state.lives -= 1
if self.game_state.lives <= 0:
    self.game_state.status = "LOSS"
if self.game_state.level > self.nbr_levels:
    self.game_state.status = "WIN"

# After (m4_play_events.py)
if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
    self.game_state.status = "PAUSE"
    return True
return False
```
- **Solution & Why:** Enforced the **Single Source of Truth** principle: `PlayEvent` handles only input-triggered navigation (`ESC` -> `PAUSE`), while `Gameplay` owns all simulation rules (`time_left`, `lives`, `WIN`/`LOSS`).

#### Bug B2: Redundant full-screen fills & post-transition renders
- **File & Function:** `GameLoop.game_loop()` (`m7_game_loop.py`) and `Gameplay.update_and_render()` (`m8_gameplay.py`)
- **What Happened & Why It Failed:** `GameLoop.game_loop()` ran `self.screen.fill(Rgb.BLACK)` on every single frame—even during `PLAY` right before `Renderer.render_all()` blitted an opaque full-screen `maze_surface` over it, and during `MENU`/`HIGHSCORES`/`INSTRUCTIONS` which called `fill(Rgb.BLACK)` themselves! Also, `Gameplay.update_and_render()` still called `render_all()` after `check_collisions()` or `advance_level()` transitioned status to `"LOSS"` or `"WIN"`.
- **Solution & Why:** Removed the blanket `fill(Rgb.BLACK)` from `GameLoop.game_loop()`, let each page own its background (allowing `PausePage` to render a translucent overlay on top of the live frozen maze via `gameplay.render_only()`), and added early returns in `_step_simulation()` on non-`PLAY` transitions.

#### Bug B3: Replay reset & Win/Loss soft-lock
- **File & Function:** `MenuEvent` (`m1_menu_events.py`), `PauseEvent` (`m5_pause_events.py`), `WinLossEvent` (`m6_win_loss_events.py`)
- **What Happened & Why It Failed:** Starting a new game relied lazily on `if not self.session_active` on the first `PLAY` frame, didn't reset Cheat Mode flags when returning to menu, and `WinLossEvent` had no `ESC` handler—if a player didn't want to type a name, pressing `Enter` on an empty box did nothing, soft-locking them on the Win/Loss screen.
- **Solution & Why:** `MenuEvent` and `PauseEvent` explicitly call `gameplay_page.cheat.reset()` and `gameplay_page.start_new_game()` on new game / exit to menu, and `WinLossEvent` lets `ESC` skip score saving cleanly.

---

### C. Highscores & Input Validation

#### Bug C1: `str.isspace()` allowed `\t` and `\n`, and `highscores` grew unbounded
- **File & Function:** `WinLossEvent.run_event()` (`m6_win_loss_events.py`), `NameScore.valide()` (`m2_pydantic_classes.py`), `HigherScore.add_new_score()` (`m1_highscores_system.py`)
- **What Happened & Why It Failed:** In Python, `"\t".isspace()` and `"\n".isspace()` return `True`, allowing invisible control characters into saved player names. Also, `NameScore` accepted `"   "` (all spaces), and `HigherScore.add_new_score()` kept appending to `self.highscores` without trimming it to match `top_10_scores`.
- **Solution & Why:** Restricted input to `char.isprintable() and (char.isalnum() or char == " ")`, rejected blank `.strip()` names in `NameScore`, and synced `self.highscores = list(self.top_10_scores)` immediately on save.

---

### D. Maze Generation & Reachability

#### Bug D1: Unhandled `MazeGenerator` failure & disconnected pacgums/spawns
- **File & Function:** `MazeBoard.generate_raw_maze()`, `populate_collectibles()`, `find_spawn_position()` (`src/d5_display/d3_gameplay/m1_maze_board.py`)
- **What Happened & Why It Failed:**
  1. `generate_raw_maze` had no `try/except` or dimension check despite its docstring promising a fallback.
  2. `populate_collectibles` placed items on any non-`15` tile without verifying reachability from Pac-Man's spawn, and sampled before `find_spawn_position()` ran—so if a pacgum landed on the center spawn tile, `find_spawn_position()` deleted it (`remaining_pacgums` dropped by 1 before the level even started!).
  3. `random.sample()` mutated Python's global RNG state.
- **Before vs. After:**
```python
# Before (m1_maze_board.py)
for x, y in random.sample(regular, count):
    self.grid[y][x] = TileType.PACGUM
# ... later in Gameplay:
self.spawn_pos = self.board.find_spawn_position()  # calls consume_tile(x, y)!

# After (m1_maze_board.py)
self.spawn_pos = self.find_nearest_open(self.width // 2, self.height // 2)
self.reachable = self._compute_reachable(*self.spawn_pos)
self.corner_spawns = self._compute_corner_spawns()  # guaranteed in self.reachable
excluded = set(self.corner_spawns) | {self.spawn_pos}
regular = sorted(pos for pos in self.reachable if pos not in excluded)
for x, y in random.Random(self.seed).sample(regular, count): ...
```
- **Solution & Why:** Computing BFS reachability from `spawn_pos` first and using a local `random.Random(self.seed)` mathematically guarantees that every level is 100% winnable, reproducible, and resilient against malformed generator outputs via `_build_fallback_maze()`.

---

### E. Ghost AI & Movement Physics

#### Bug E1: Ghost AI evaluated 3 consecutive frames per intersection
- **File & Function:** `GhostController.update()` (`m5_ghost.py`)
- **What Happened & Why It Failed:** `is_near_center()` returns `True` within `<= speed` pixels (`tx - 2`, `tx`, `tx + 2`). That meant a ghost crossing a tile center evaluated `choose_next_direction()` and ran BFS up to **3 frames in a row** on the same tile, risking mid-turn jitter if `occupied` changed.
- **Solution & Why:** Added `self._last_decision_tile` so a ghost computes its intersection decision **once** per tile entry (`_last_decision_tile != (gx, gy)`), resetting when it leaves that tile. Also boosted `eaten_speed` (`normal_speed * 2`) so eaten eyes return to spawn swiftly like arcade Pac-Man.

#### Bug E2: High-speed movement missed turns & risked wall clipping
- **File & Function:** `MovementController.advance_position()` (`m3_movement.py`)
- **What Happened & Why It Failed:** Moving by a single `speed` jump per frame fails when `speed` is boosted (`1.5x` or `2.0x`), because an entity can jump past the `is_near_center()` window in one frame and miss a corridor turn or overshoot a tile wall.
- **Solution & Why:** Replaced the single step with **sub-stepping** (`_advance_substep` in chunks of `<= 1.0 px`). Because each micro-step moves at most 1 pixel, `is_near_center()` is guaranteed to catch every intersection cleanly at any speed multiplier (`1.0x`, `1.5x`, `2.0x`) without wall clipping.

---

### F. UI, HUD & Navigation Bugs

#### Bug F1: Crushed HUD height & hardcoded space padding
- **File & Function:** `Renderer.__init__()` (`m6_renderer.py`) and `HUD.print_hud()` (`m4_hud.py`)
- **What Happened & Why It Failed:** `self.hud_height = self.screen_h // 100` allocated only **10 pixels** at 1080p for a 35pt font, and `HUD` separated `Score`, `Lives`, `Level`, and `Time left` with 22 hardcoded spaces (`"                      "`), causing shifting columns and right-edge clipping at smaller resolutions.
- **Solution & Why:** Dedicated `hud_height = max(56, int(height * 0.065))` with proportional x-coordinates, life dots, color-coded timer warnings, and right-aligned status pills.

#### Bug F2: Inverted vertical prompts on `LossPage` & `WinPage`
- **File & Function:** `LossPage.print_loss_page()` (`m6_loss_page.py`) and `WinPage.print_win_page()` (`m7_win_page.py`)
- **What Happened & Why It Failed:** `"Your score is: ..."` was placed at `0.25 * height`, while `"Enter your name below to save your score"` was placed *above* it at `0.17 * height`—so the score sat between the prompt and the input text (`0.35 * height`).
- **Solution & Why:** Replaced raw floating lines with a centered card flowing cleanly top-to-bottom: Title -> Final Score -> Prompt -> Styled Input Box (with blinking cursor & `len/10` counter) -> Save/Skip footer.

#### Bug F3: Dead `Enter` key on `HighscoresPage` & `InstructionsPage`
- **File & Function:** `HighscoresPage`, `InstructionsPage`, `HighScoresEvent`, `InstructionsEvents`
- **What Happened & Why It Failed:** Both pages had only one button (`"previous"`), yet initialized `self.pos = 0` and only allowed returning to `MENU` when `self.pos == 1`. Pressing `Enter` right after opening either screen did nothing until the user pressed `Up`/`Down`.
- **Solution & Why:** Focused the `Back to Menu [ESC]` button by default (`pos = 1`) and accepted `Enter`, `Space`, `ESC`, `Backspace`, and mouse clicks immediately.

---

## 3. Low-Spec ("Potato PC") Performance Optimizations Explained

### 1. Replacing `set_at()` Nested Loops with `pygame.draw.rect` & O(1) Dot Erasure
- **Why Original Code Was Slow:** `Renderer.fill_rect()` ran nested Python `for py ... for px ...: self.maze_surface.set_at((px, py), color)` loops. Clearing a `1920x1080` surface executed **2,073,600 Python function calls** per level load—stalling for seconds on low-end CPUs. Meanwhile, `render_all()` looped over all `width * height` grid tiles every frame to blit Pacgums.
- **How It Works Now:**
  - `bake_walls()` uses native C-level `Surface.fill()` and `pygame.draw.rect()`.
  - `bake_pacgums()` bakes all regular Pacgums onto `playfield_surface` once per level. When Pac-Man eats a dot, `erase_pacgum(gx, gy)` copies only that single `tile_size x tile_size` rectangle back from `maze_surface`—**O(1)** work per eaten dot instead of re-blitting dozens of tiles every frame.

### 2. Sprite Scale Caching, `.convert()` Format Matching & Font Caching
- **Why Original Code Was Slow:** Unconverted surfaces (like `instructions.jpeg`) force Pygame to convert pixel formats on the CPU during every blit, and `font.render()` re-rasterizes glyphs from scratch every frame even when text hasn't changed.
- **How It Works Now:**
  - All sprites are `.convert_alpha()` / `.convert()` converted once at load time, and `Renderer._scaled_cache` stores scaled sprites per `tile_size` so resizing only scales once.
  - `Printer.render_cached()` and `Renderer._popup_cache` cache rendered text surfaces by `(font_id, text, color, background)`, eliminating redundant font rasterization on static HUD/menu labels.

### 3. Per-Board BFS Distance-Map Caching (`src/d5_display/d3_gameplay/m2_bfs.py`)
- **Why Original Code Was Slow:** Previously, whenever 2–4 ghosts checked intersections (or while frightened for 420 frames), `get_distance_map(board, px, py)` ran a full-grid BFS from scratch repeatedly—even though Pac-Man stays on the same tile for ~20 frames and eaten ghosts' spawn corners never move!
- **How It Works Now:** `Bfs` caches `(target_x, target_y) -> dist_map` per `MazeBoard` instance (bounded to 128 entries, cleared on level load). Because maze walls are immutable during a level, a cached BFS map for a resolved target tile `(tx, ty)` is **100% mathematically identical** to recomputing it, cutting pathfinding CPU work dramatically with zero AI behavior change.

### 4. `dt`-Based Simulation Pacing with Anti-Stutter Window (`m8_gameplay.py`)
- **Why It Matters on Low-End Hardware:** Frame-counting (`frame_counter % 60`) causes the level timer to run at half speed if a PC drops to 30 FPS. Using `dt = clock.tick(60) / 1000.0` keeps the timer accurate in real seconds, snapping normal 60 Hz jitter (`0.011 <= dt <= 0.024`) to 1 clean tick (zero micro-stutter) and capping lag-spike catchup at `steps < 3` to prevent spiral-of-death freezes.

---

## 4. Architecture of the New Features

### Adaptive Window Sizing & `F11` Fullscreen Live Reflow (`on_resize`)
- At startup, `pick_window_resolution()` reads desktop dimensions (`get_desktop_sizes()` / `Info()`) and picks a 16:9 resizable window occupying ~86–88% of the monitor.
- Pressing `F11` anywhere calls `GameLoop.toggle_fullscreen()`, which records `_windowed_size`, switches to `pygame.FULLSCREEN` at `_desktop_size` (and clears flags via `set_mode(..., 0)` before restoring `pygame.RESIZABLE` when toggling back so SDL2 never gets stuck at fullscreen dimensions).
- Both `F11` and `VIDEORESIZE` invoke `GameLoop.on_resize(w, h)`, cascading down to `Printer`, all UI pages, `HUD`, `Renderer` (recomputing `tile_size`, offsets, and re-baking remaining pacgums from `board.grid`), and `Gameplay` (proportionally rescaling entity `pixel_x`/`pixel_y` by `new_ts / old_ts`) without disturbing active game state.

### Native Vector/Card `InstructionsPage`
- `InstructionsPage._build_layout()` renders a responsive 2×2 card grid (`INSTRUCTION_SECTIONS`) onto a cached `Surface` whenever resolution changes, using `_wrap_text()` to guarantee text never overflows at any resolution (`800x600` to `1920x1080+`), vector-drawn Pac-Man/pellet/screen badges, and a clickable `Back to Menu [ESC]` footer.

### Interactive Floating Cheat Mode Window (`CheatController`)
- Toggling `C` opens a translucent (`pygame.SRCALPHA`) bordered overlay anchored below the HUD on the top-right.
- Supports both hotkeys (`I` Invincibility, `S` Speed Boost `1.0x`/`1.5x`/`2.0x`, `N` Skip Level, `P` +500 Score, `T` Refill Timer, `C` Close) and mouse hover/clicks via `_button_rects`.
- Turning Cheat Mode off (`C` or `Close Panel`) invokes `CheatController.reset()`, immediately disabling `invinc_mode` and restoring `player.speed_multiplier = 1.0`.

---

## 5. Key Engineering Takeaways Checklist

- [ ] **Single Source of Truth:** Never mutate the same state (`lives`, `time_left`, `status`) from two modules (`PlayEvent` and `Gameplay`).
- [ ] **Never Hardcode Relative Paths or `"/"` Separators:** Always resolve bundle assets vs. writable user data cleanly with `pathlib` / `os.path` so CLI, double-click, Windows, Linux, and PyInstaller builds all work identically.
- [ ] **Always Specify `encoding="utf-8"`:** Never rely on OS default encodings when reading or writing JSON/text files.
- [ ] **Validate External Libraries & Invariants:** Wrap third-party generators (`MazeGenerator`) in fallbacks and prove invariants (reachability from spawn) before spawning items.
- [ ] **Sub-Step Physics for Variable Speeds:** Never step further than your collision/turn tolerance in a single physics step; sub-step at `<= 1 px` or continuous ray/segment checks.
- [ ] **Cache Immutable Work:** Pre-bake static geometry, match surface pixel formats (`.convert()`), cache scaled sprites & rendered fonts, and memoize invariant pathfinding maps.
- [ ] **Design UI for Arbitrary Resolutions:** Compute layouts proportionally from `(width, height)`, wrap text against container bounds, and centralize reflow in `on_resize()`.
