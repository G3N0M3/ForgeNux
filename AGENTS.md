# ForgeNux — Project Rules for AI Agents

**ForgeNux** is a turn-based blacksmithing roguelite built with Python 3.12 + Rich, launched via `./play_forge` and contained completely inside this directory.

## Core Invariants

1. **Program Name**: Always refer to the game as **ForgeNux** in headers, banners, docs, and tests.
2. **Fixed TUI Viewport (`<= 75` chars wide × `<= 35` lines tall)**:
   - Every rendered screen (title, save slots, forge, weapon select, tribute, equip/confront, armory, encyclopedia, relic machine, relic inspect, item use, slots, soul merchant, day summary, story, boss battle, history, end) MUST fit within `VIEWPORT_WIDTH = 75` English/ASCII display columns and `VIEWPORT_HEIGHT = 35` terminal lines (including prompt lines).
   - Never use double-width emojis because terminal column widths vary; use pure ASCII or single-width characters only.
   - Keep **key hints inside screen footers/panels only**, not bracketed inside `prompt_choice` input lines (e.g., use `Select:` / `Action:` instead of `Select [N/C/E/Q]:`).
   - Keep battle **Spell descriptions** (both Ready and Cooldown), **Soul Merchant item descriptions**, and **Relic descriptions** untruncated.
3. **Engine / UI Separation**:
   - Keep pure, deterministic game state, forging math, relic/item rules, story beats, and combat logic in `forge/engine/` (`weapons.py`, `relics.py`, `items.py`, `story.py`, `combat.py`, `engine.py`) with injectable `random.Random` seeds and zero Rich imports.
   - Keep Rich terminal rendering and input prompts in `forge/ui/` (`viewport.py`, `art.py`, `screens.py`) and `forge/app.py`, exposing pure `build_*` renderable functions so `tests/test_viewport.py` can validate dimensions without a live TTY.
4. **Atomic Persistence & User Save Data Protection**:
   - All persistence goes through `HistoryManager`, `SaveSlotManager`, and `EncyclopediaManager` (`forge/storage.py`), which write atomically via temp file + `os.replace` to `data/history.json`, `data/saves.json`, and `data/encyclopedia.json`.
   - **Never delete, overwrite, or run smoke tests against the real `data/` directory.** Always isolate CLI/smoke runs with `FORGENUX_DATA_DIR=$(mktemp -d)`.
   - Keep `ForgeEngine.from_dict()` and `SaveSlot.from_dict()` backwards-compatible with older save schemas by defaulting new fields cleanly so existing saves never break across updates.
5. **Non-TTY Compatibility**:
   - Gate `time.sleep` / `rich.live.Live` animations behind `if console.is_terminal:` so scripted stdin smoke tests run cleanly and instantaneously.

## Repository Map

- `./play_forge`: Executable Python entrypoint (`chmod +x`), works from any working directory (`--version` / `-V` supported).
- `forge/engine/`: `weapons.py`, `relics.py`, `items.py`, `story.py`, `combat.py`, `engine.py`.
- `forge/storage.py`: Atomic JSON persistence (`HistoryManager`, `SaveSlotManager`, `EncyclopediaManager`).
- `forge/ui/`: `viewport.py`, `art.py`, `screens.py`.
- `forge/app.py`: Main interactive game loop.
- `tests/`: `test_combat.py`, `test_engine.py`, `test_relics.py`, `test_storage.py`, `test_story.py`, and `test_viewport.py`.
- `.agents/skills/`: `git-safe-commit` (routine commit/push checks and SSH `BatchMode=yes` pushes) and `forgenux-release` (SemVer bumps, `CHANGELOG.md`, annotated tags, SSH push).

## Verification Commands

- Run full test suite: `pytest -v`
- Verify executable entrypoint safely (isolated from user saves):
  `tmp=$(mktemp -d) && printf 'q\n' | FORGENUX_DATA_DIR="$tmp" ./play_forge >/dev/null && rm -rf "$tmp"`
