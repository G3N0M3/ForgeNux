# ForgeNux

**ForgeNux** (*Forge + Linux*) is a turn-based, push-your-luck blacksmithing roguelite for the Linux terminal built with Python and [Rich](https://github.com/Textualize/rich), rendered inside a fixed **75-column × 35-line** pure-ASCII TUI viewport.

## Requirements & Installation

- **Python**: `3.10+` (tested on `3.12`)
- **Dependency**: `rich>=13.0` (`pip install rich`)
- **Terminal**: At least **75 columns × 35 lines**

Clone the repository, install `rich`, and launch **ForgeNux**:

```bash
git clone https://github.com/G3N0M3/ForgeNux.git
cd ForgeNux
python3 -m venv .venv
source .venv/bin/activate
pip install rich
./play_forge
```

Once installed, you can launch `./play_forge` from any directory (or check the game version):

```bash
./play_forge --version
```

## Core Mechanics

1. **Integrated Sword List & 3 Lives:** Each dawn, Ignis-Vael adds **3 swords** to your unlimited **Sword List** (`[N]`) and sets an escalating `$` demand (`$50` Day 1 → `$40,380` Day 29, then `$50,000` cumulative tribute on Day 30). You start with **3 Lives**. Any sword on the anvil at dusk is auto-stored cleanly.
2. **5-Outcome Slot Forging:** Every strike (`[S]`) rolls a weighted pool across **5 outcomes** dynamically scaled by Strike Level (`0% BREAK` at Lv 0):
   - **BREAK:** Sword shatters (can be revived with *Soul Mender* or caught by *Quench Oil* / *Lucky Horseshoe* / *Phoenix Vial*).
   - **DAMAGED:** `-1` Strike level and `-10%` `$` value while still adding `+1` toward Hit Frenzy.
   - **KEEP / SUCCESS / BIG SUCCESS:** Hold (`KEEP`), climb `+1` level (`SUCCESS`), or jump `+2` levels (`BIG_SUCCESS`).
3. **Repeating Hit Frenzy:** Every **10** non-`BREAK` strikes on a blade triggers a **5-hit Hit Frenzy** (`0% BREAK` while other outcomes remain active), repeating every 10 hits.
4. **8 Weapons × 6 Evolutions, Armory (`[A]`), & Encyclopedia (`[D]` / `[E]`):** Forge **Dagger**, **Longsword**, **Twig → Cosmic Grove**, **Rusty Nail → Eclipse of Death**, **Greatsword**, **Glass Shard → Astral Singularity**, **Bent Spoon → Sovereign's Decree**, and **Runeblade**, evolving at Strike Levels **10, 20, 30, 40, and 50**.
   - Install up to **3 swords** in your **Forge Armory (`[A]`)** to activate **16 stage-exact passive effects** (evolving past a stage removes that stage's effect; retrieve anytime).
   - Browse all **48** weapon forms in the **Sword Encyclopedia (`[E]` Title / `[D]` Forge)**—only seen forms reveal their sprite, passive, or Apex Spell.
5. **Relic Machine (`[R]` / `[M]`) & 33 Relics:** Feed spare swords (`[R]`) for Relic Swords, then buy **1–4 Sword Relics** (`[M]`, max **8** equipped; inspect/remove in `[I]`), including daily shop refreshes, surplus tribute carryover (`Tribute Ledger`), and Armory synergies (`Museum Plaque`).
6. **Wandering Soul Merchant (`[W]`) & 35 Items:** Visits **every 3 days** (Days 3, 6, 9, ...) and stays open **all day** selling extra swords, permanent slot mods, next-strike buffs, active-blade scrolls/wards, *Soul Bell*, *Relic Chisel*, and *Soul Mender* (`[U]`).
7. **Day 30 Betrayal, Equip (`[H]`), Boss Battle (`Attack / Block / Spell`), & Endless Dragons (`[C]`):** At Day 30 dawn, the Soul Merchant warns you to keep a strong (**Lv 20+**) sword out of the final `$50,000` tribute. Equip your chosen sword (`[H]` in Forge/Tribute, or at the `[E]` pre-tribute prompt) to protect it from Tribute and wield it in the ambush & turn-based **Attack / Block / Spell** duel featuring **8 unique Form 6/6 (Lv 50+) Apex Spells** (with full descriptions shown both when Ready and on Cooldown).
   - Defeating a dragon refreshes your **HP to full** (`lives = max_lives`).
   - In **Endless Mode (`Day 31+`)**, `[H]` Equip persists across days and `[C]` Dragon lets you confront scaling Rival Wyrms anytime for daily bounties (`+$` and `+1 Relic Sword`) or rematches.
8. **3 Persistent Save Slots (`[C]` / `[Q]`):** Save your run into Slot `1–3` (`[Q]`) and resume anytime from that save point (`[C]`), overwriting or deleting (with confirmation) only when you choose.

## Controls

- `[N]` Pick a sword from your integrated Sword List
- `[S]` Strike the active sword on the anvil
- `[K]` Store active sword back into your Sword List
- `[T]` Toggle Tribute selection (handed over at `[E] End Day`)
- `[H]` Equip a combat sword (Day 30 Finale & Endless Mode; protects from Tribute)
- `[C]` Confront a scaling Rival Wyrm (Endless Mode `Day 31+`; winning refreshes HP)
- `[R]` Feed active sword to Relic Machine (`+1 Relic Sword`)
- `[A]` Open Forge Armory (`3` installed sword slots with stage-exact passives)
- `[D]` Open Sword Encyclopedia (`[E]` on Title Screen)
- `[M]` Open Relic Machine Shop (`1–4` Sword Relics; `[F]` refresh with *Reroll Gear*)
- `[I]` Inspect or remove equipped relics (`max 8`)
- `[U]` Use consumable items (`[P]` / `[X]` paginated)
- `[V]` View full 5-consequence Forging Slots breakdown
- `[W]` Visit the Wandering Soul Merchant (open all day on Days 3, 6, 9, ...)
- `[E]` End the current day
- `[Q]` Save run to Slot `1–3` or Exit without saving

## Save Data & Isolation

Saves, run history, and Encyclopedia progress persist atomically in `data/`:
- `data/saves.json`
- `data/history.json`
- `data/encyclopedia.json`

Override the persistence directory at any time with `FORGENUX_DATA_DIR` (recommended for automated runs or smoke tests):

```bash
tmp=$(mktemp -d) && printf 'q\n' | FORGENUX_DATA_DIR="$tmp" ./play_forge >/dev/null && rm -rf "$tmp"
```

## Versioning & Releases

- Version source of truth: [`forge/__init__.py`](forge/__init__.py) (`__version__`) and [`pyproject.toml`](pyproject.toml).
- Release history is tracked in [`CHANGELOG.md`](CHANGELOG.md) with matching git tags (`vX.Y.Z`).

## Running Tests

```bash
pytest -v
```
