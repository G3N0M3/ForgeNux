# Changelog

All notable changes to **ForgeNux** are documented in this file.

This project adheres to [Semantic Versioning](https://semver.org/): `MAJOR.MINOR.PATCH`
with git release tags (`v1.0.0`, `v1.1.0`, etc.).

## [1.1.0] - 2026-12-17

### Added
- **Day 30 Pre-Tribute Sword Equip (`[H]`)**: Equip any owned sword on Day 30 (from the Forge, `[T]` Tribute screen, or the pre-tribute confirmation prompt at `[E] End Day`) to protect it from Tribute and wield that specific blade in the Ignis-Vael ambush & battle.
- **Endless Mode Dragon Confrontations (`[C]`)**: Unlocked `[H]` Equip (persisting across Endless days) and `[C] Dragon` confrontation in Endless Mode (`Day 31+`) to challenge scaling Rival Wyrms (*Ashen Wyrm*, *Cinder Sovereign*, *Abyssal Drake*, *Elder Wyrm Mk.N*) for daily bounties (`+$` and `+1 Relic Sword`) or rematches.
- **Save Slot Delete Confirmation**: Added an explicit `[Y/N]` confirmation prompt (defaulting safely to `N`) highlighting the target slot's Day and `$` before deleting an occupied save slot.
- **Git & Release Skills + Installation Docs**: Added project-local `.agents/skills/git-safe-commit` and `.agents/skills/forgenux-release`, and documented clone + `venv` setup steps in `README.md`.

### Fixed
- **Battle Spell Descriptions**: Displayed full, unclipped Form 6/6 Apex Spell descriptions in combat both when Ready and while on Cooldown.

## [1.0.0] - 2026-12-09

### Added
- **Core Forging Loop**: 5-outcome weighted forging (`BREAK`, `DAMAGED`, `KEEP`, `SUCCESS`, `BIG_SUCCESS`) with dynamic Strike Level probability scaling (`0%` initial `BREAK`).
- **Hit Frenzy**: Repeatable 5-hit `0% BREAK` Frenzy mode every 10 non-`BREAK` strikes (`DAMAGED`, `KEEP`, `SUCCESS`, `BIG_SUCCESS`).
- **8 Weapon Families × 6 Evolution Stages**: 48 total sword forms evolving at Strike Levels `10, 20, 30, 40, and 50`, with unique ASCII stage sprites.
- **3-Slot Forge Armory (`[A]`)**: Install crafted swords for **16 stage-exact passive effects** and retrieve them anytime back into your Sword List.
- **33 Relics & 35 Soul Merchant Items**: Daily 3-relic Relic Machine (`[M]`, max 8 equipped, `Reroll Gear` daily refresh, `Tribute Ledger` carryover, `Museum Plaque` Armory synergy) and all-day Wandering Soul Merchant (`[W]` every 3rd day).
- **Sword Encyclopedia (`[E]` / `[D]`)**: Persistent codex tracking all 48 discovered forms with sprites, traits, installed passives, and Apex Spells.
- **3 Persistent Save Slots (`[C]` / `[Q]`)**: Atomic JSON persistence (`data/saves.json`, `data/history.json`, `data/encyclopedia.json`) with `FORGENUX_DATA_DIR` isolation support.
- **Day 30 Finale & Boss Battle**: Soul Merchant betrayal warning at Day 30 dawn, `$50,000` cumulative Tribute, Lv 20+ ambush parry check, and turn-based **Attack / Block / Spell** duel against Ignis-Vael featuring 8 unique Form 6/6 Apex Spells.
- **Fixed `75×35` Pure-ASCII TUI**: Viewport-verified Rich interface plus `./play_forge --version`.
