"""Main interactive TUI game loop for ForgeNux."""

from __future__ import annotations

import time

from forge.engine.combat import AMBUSH_MIN_STRIKES, DragonBattle
from forge.engine.engine import FINALE_DAY, FINALE_QUOTA, ForgeEngine, RunPhase
from forge.engine.items import StrikeOutcome
from forge.engine.story import (
    AMBUSH_DEATH_BEAT,
    AMBUSH_SURVIVED_BEAT,
    DRAGON_BETRAYAL_BEAT,
    PROLOGUE_BEAT,
)
from forge.engine.weapons import WEAPONS, passive_for_form
from forge.storage import EncyclopediaManager, HistoryManager, SaveSlotManager
from forge.ui.screens import (
    DRAGON_TUTORIAL_STEPS,
    build_armory_screen,
    build_boss_battle_screen,
    build_day30_merchant_warning_screen,
    build_day_summary_screen,
    build_encyclopedia_screen,
    build_end_screen,
    build_equip_sword_screen,
    build_forge_screen,
    build_item_use_screen,
    build_relic_inspect_screen,
    build_relic_machine_screen,
    build_save_slots_screen,
    build_slots_screen,
    build_soul_merchant_screen,
    build_story_screen,
    build_title_screen,
    build_tribute_screen,
    build_weapon_select_screen,
)
from forge.ui.viewport import create_console, press_enter, prompt_choice, render_screen


def _flash_delay(console, seconds: float = 0.25) -> None:
    """Brief dramatic pause on live TTY only; zero delay in scripted runs."""
    if console.is_terminal:
        time.sleep(seconds)


def _handle_weapon_select(console, engine: ForgeEngine) -> tuple[str, str]:
    if not engine.swords:
        return "No swords in your list. Press [E] to end day.", "red"
    per_page = 8
    page = 0
    while True:
        total_pages = max(1, (len(engine.swords) + per_page - 1) // per_page)
        page = max(0, min(page, total_pages - 1))
        render_screen(
            console,
            build_weapon_select_screen(engine, page=page, per_page=per_page),
        )
        start = page * per_page
        shown = engine.swords[start : start + per_page]
        valid = [str(i) for i in range(1, len(shown) + 1)] + ["b"]
        if total_pages > 1:
            valid.extend(["p", "x"])
        prompt_str = f"Pick [1-{len(shown)} / B]:" if shown else "Back [B]:"
        choice = prompt_choice(console, prompt_str, valid)
        if choice == "b":
            return "Cancelled sword selection.", "dim"
        if choice == "p" and total_pages > 1:
            page = (page - 1) % total_pages
            continue
        if choice == "x" and total_pages > 1:
            page = (page + 1) % total_pages
            continue

        res = engine.start_blade(start + int(choice) - 1)
        return res.message, ("bright_green" if res.ok else "red")


def _handle_tribute_select(console, engine: ForgeEngine) -> tuple[str, str]:
    owned = engine.all_owned_blades()
    if not owned:
        return "You have no swords to select for Tribute.", "red"
    per_page = 8
    page = 0
    last_msg = f"Tribute selected: ${engine.tribute_today:,} / ${engine.current_quota:,}."
    last_style = "yellow"
    while True:
        owned = engine.all_owned_blades()
        total_pages = max(1, (len(owned) + per_page - 1) // per_page)
        page = max(0, min(page, total_pages - 1))
        render_screen(
            console,
            build_tribute_screen(engine, page=page, per_page=per_page),
        )
        start = page * per_page
        shown = owned[start : start + per_page]
        valid = [str(i) for i in range(1, len(shown) + 1)] + ["b"]
        if engine.can_equip_blade:
            valid.append("h")
        if total_pages > 1:
            valid.extend(["p", "x"])
        h_part = "/H" if engine.can_equip_blade else ""
        prompt_str = f"Toggle [1-{len(shown)}{h_part} / B]:" if shown else "Back [B]:"
        choice = prompt_choice(console, prompt_str, valid, default="b")
        if choice == "b":
            return last_msg, last_style
        if choice == "h" and engine.can_equip_blade:
            last_msg, last_style = _handle_equip_sword(console, engine)
            continue
        if choice == "p" and total_pages > 1:
            page = (page - 1) % total_pages
            continue
        if choice == "x" and total_pages > 1:
            page = (page + 1) % total_pages
            continue

        res = engine.toggle_tribute_at(start + int(choice) - 1)
        last_msg = res.message
        last_style = "bold yellow" if res.ok else "red"


def _run_equip_screen(
    console,
    engine: ForgeEngine,
    *,
    pre_tribute: bool = False,
    confront: bool = False,
) -> tuple[bool, str, str]:
    per_page = 8
    page = 0
    eq = engine.equipped_blade
    if confront:
        d_name, d_hp, _ = engine.next_endless_dragon()
        if eq is not None:
            notice = f"Ready to confront {d_name} ({d_hp} HP) with {eq.name}!"
            notice_style = "bold bright_green"
        else:
            notice = f"Pick a sword [1-N] to equip or press [C] to confront {d_name}!"
            notice_style = "bold yellow"
    elif pre_tribute:
        if eq is None:
            notice = "No sword equipped! Pick [1-N] to equip before Tribute (or [E] anyway)."
            notice_style = "bold yellow"
        elif eq.strikes < AMBUSH_MIN_STRIKES:
            notice = f"WARN: Equipped sword is Lv {eq.strikes} (< Lv {AMBUSH_MIN_STRIKES})!"
            notice_style = "bold red"
        else:
            notice = f"Ready! Press [E] to pay Tribute with {eq.name} equipped, or swap [1-N]."
            notice_style = "bold bright_green"
    else:
        notice = "Pick a sword [1-N] to equip for dragon combat."
        notice_style = "bright_cyan"

    while True:
        owned = engine.all_owned_blades()
        total_pages = max(1, (len(owned) + per_page - 1) // per_page)
        page = max(0, min(page, total_pages - 1))
        render_screen(
            console,
            build_equip_sword_screen(
                engine,
                pre_tribute=pre_tribute,
                confront=confront,
                page=page,
                per_page=per_page,
                notice=notice,
                notice_style=notice_style,
            ),
        )
        start = page * per_page
        shown = owned[start : start + per_page]
        valid = [str(i) for i in range(1, len(shown) + 1)] + ["b"]
        if engine.equipped_blade is not None:
            valid.append("0")
        if total_pages > 1:
            valid.extend(["p", "x"])
        if pre_tribute:
            valid.append("e")
        if confront and (engine.equipped_blade is not None or engine.remaining_combat_swords()):
            valid.append("c")

        parts: list[str] = []
        if shown:
            parts.append(f"1-{len(shown)}")
        if engine.equipped_blade is not None:
            parts.append("0=Unequip")
        if confront and "c" in valid:
            parts.append("C=Fight Dragon")
        if pre_tribute:
            parts.append("E=Pay Tribute")
        parts.append("B=Cancel" if (pre_tribute or confront) else "B=Back")
        choice = prompt_choice(console, f"Equip [{', '.join(parts)}]:", valid, default="b")

        if choice == "b":
            return False, notice, notice_style
        if choice == "e" and pre_tribute:
            return True, notice, notice_style
        if choice == "c" and confront:
            return True, notice, notice_style
        if choice == "p" and total_pages > 1:
            page = (page - 1) % total_pages
            continue
        if choice == "x" and total_pages > 1:
            page = (page + 1) % total_pages
            continue
        if choice == "0":
            res = engine.unequip_blade()
            notice = res.message
            notice_style = "yellow" if res.ok else "red"
            continue

        res = engine.equip_blade_at(start + int(choice) - 1)
        notice = res.message
        if res.ok and pre_tribute and engine.tribute_today < engine.current_quota:
            notice = f"{res.message} Tribute now SHORT!"
            notice_style = "bold yellow"
        else:
            notice_style = "bold bright_cyan" if res.ok else "red"


def _handle_equip_sword(console, engine: ForgeEngine) -> tuple[str, str]:
    if not engine.can_equip_blade:
        return f"Combat equip unlocks on Day {FINALE_DAY}.", "dim"
    if not engine.all_owned_blades():
        return "You have no swords in your list or anvil to equip.", "red"
    _, msg, style = _run_equip_screen(console, engine, pre_tribute=False)
    eq = engine.equipped_blade
    if eq is not None:
        return f"Equipped {eq.name} (Lv {eq.strikes}) for battle!", "bold bright_cyan"
    return msg, style


def _handle_pre_tribute_equip(console, engine: ForgeEngine) -> bool:
    confirmed, _, _ = _run_equip_screen(console, engine, pre_tribute=True)
    return confirmed


def _handle_confront_dragon(console, engine: ForgeEngine) -> tuple[str, str]:
    if not engine.endless:
        return f"Endless dragon fights unlock after Day {FINALE_DAY} victory.", "dim"
    if not engine.remaining_combat_swords():
        return "You have no swords to confront a dragon!", "red"
    confirmed, _, _ = _run_equip_screen(console, engine, confront=True)
    if not confirmed:
        return "Returned to Forge.", "dim"
    blade = engine.combat_blade_for_finale()
    if blade is None:
        return "No sword available for combat!", "red"
    d_name, d_hp, d_mult = engine.next_endless_dragon()
    battle = DragonBattle(
        blade,
        lives=engine.lives,
        money=engine.money,
        rng=engine.rng,
        dragon_name=d_name,
        dragon_max_hp=d_hp,
        damage_mult=d_mult,
    )
    _run_boss_battle(console, battle)
    res = engine.finish_endless_dragon_battle(battle.player_won, d_name)
    return res.message, ("bold bright_green" if res.ok else "bold red")


def _handle_relic_machine(console, engine: ForgeEngine) -> tuple[str, str]:
    last_msg = "Visited the Relic Machine."
    last_style = "magenta"
    while True:
        render_screen(console, build_relic_machine_screen(engine))
        can_reroll = engine.has_relic("reroll_gear") and not engine.relic_reroll_used_today
        valid = [str(i) for i in range(1, len(engine.relic_shop) + 1)] + ["b"]
        if can_reroll:
            valid.append("f")
        buy_part = f"Buy [1-{len(engine.relic_shop)}]" if engine.relic_shop else ""
        reroll_part = "[F] Refresh" if can_reroll else ""
        prompt_parts = [p for p in (buy_part, reroll_part, "[B] Back") if p]
        prompt_str = " / ".join(prompt_parts) + ":"
        cmd = prompt_choice(console, prompt_str, valid, default="b")
        if cmd == "b":
            return last_msg, last_style
        if cmd == "f":
            res = engine.refresh_relic_shop_free()
            last_msg = res.message
            last_style = "bright_cyan" if res.ok else "red"
            continue
        res = engine.buy_relic(int(cmd) - 1)
        last_msg = res.message
        last_style = "bright_magenta" if res.ok else "red"
        if not res.ok:
            return res.message, "red"


def _handle_inspect_relics(console, engine: ForgeEngine) -> tuple[str, str]:
    while True:
        render_screen(console, build_relic_inspect_screen(engine))
        if not engine.relics:
            prompt_choice(console, "Back [B]:", ["b"], default="b")
            return "Inspected relics.", "dim"
        valid = [str(i) for i in range(1, len(engine.relics) + 1)] + ["b"]
        cmd = prompt_choice(
            console,
            f"Remove [1-{len(engine.relics)}] or [B] Back:",
            valid,
            default="b",
        )
        if cmd == "b":
            return "Inspected relics.", "dim"
        res = engine.remove_relic(int(cmd) - 1)
        return res.message, ("yellow" if res.ok else "red")


def _handle_use_item(console, engine: ForgeEngine) -> tuple[str, str]:
    if not engine.grouped_items():
        return "No consumable items in inventory.", "dim"
    per_page = 8
    page = 0
    while True:
        grouped = engine.grouped_items()
        total_pages = max(1, (len(grouped) + per_page - 1) // per_page)
        page = max(0, min(page, total_pages - 1))
        render_screen(console, build_item_use_screen(engine, page=page, per_page=per_page))
        start = page * per_page
        shown = grouped[start : start + per_page]
        valid = [str(i) for i in range(1, len(shown) + 1)] + ["b"]
        if total_pages > 1:
            valid.extend(["p", "x"])
        cmd = prompt_choice(console, f"Use Item [1-{len(shown)} / B]:", valid, default="b")
        if cmd == "b":
            return "Kept items.", "dim"
        if cmd == "p" and total_pages > 1:
            page = (page - 1) % total_pages
            continue
        if cmd == "x" and total_pages > 1:
            page = (page + 1) % total_pages
            continue
        item, _ = shown[int(cmd) - 1]
        res = engine.use_item_by_id(item.id)
        return res.message, ("bright_cyan" if res.ok else "red")


def _handle_soul_merchant(console, engine: ForgeEngine) -> tuple[str, str]:
    if not engine.soul_merchant_here:
        return (
            f"Soul Merchant visits every 3 days (next: Day {engine.next_soul_merchant_day()}).",
            "dim",
        )
    notice = ""
    notice_style = "white"
    while True:
        render_screen(
            console,
            build_soul_merchant_screen(engine, notice=notice, notice_style=notice_style),
        )
        n_swords = len(engine.soul_swords)
        n_items = len(engine.soul_items)
        total = n_swords + n_items
        valid = [str(i) for i in range(1, total + 1)] + ["b"]
        prompt_str = f"Buy [1-{total}] or [B] Back:" if total > 0 else "Back [B]:"
        cmd = prompt_choice(console, prompt_str, valid, default="b")
        if cmd == "b":
            return (notice or "Returned from Soul Merchant.", notice_style if notice else "dim")
        idx = int(cmd) - 1
        if idx < n_swords:
            res = engine.buy_soul_sword(idx)
        else:
            res = engine.buy_soul_item(idx - n_swords)
        notice = res.message
        notice_style = "bright_green" if res.ok else "red"


def _run_dragon_tutorial(console, engine: ForgeEngine) -> None:
    """Walk the player through each Forge UI zone using spotlight dimming."""
    for zone, title, line1, line2 in DRAGON_TUTORIAL_STEPS:
        render_screen(
            console,
            build_forge_screen(
                engine,
                notice="Ignis-Vael's Forging Briefing",
                notice_style="bold yellow",
                highlight_zone=zone,
                dragon_tip=(title, line1, line2),
            ),
        )
        cmd = prompt_choice(console, "Tutorial [Enter=Next / S=Skip]:", ["", "s"], default="")
        if cmd == "s":
            return


def _handle_load_slot(
    console,
    saves: SaveSlotManager,
) -> tuple[ForgeEngine, int] | None:
    notice = ""
    notice_style = "white"
    while True:
        render_screen(
            console,
            build_save_slots_screen(
                saves.list_slots(),
                mode="load",
                notice=notice,
                notice_style=notice_style,
            ),
        )
        cmd = prompt_choice(
            console,
            "Load [1-3], [D] Delete, or [B] Back:",
            ["1", "2", "3", "d", "b"],
            default="b",
        )
        if cmd == "b":
            return None
        if cmd == "d":
            del_cmd = prompt_choice(
                console,
                "Delete Slot [1-3] or [B] Back:",
                ["1", "2", "3", "b"],
                default="b",
            )
            if del_cmd != "b":
                slot_num = int(del_cmd)
                slots = saves.list_slots()
                target_slot = slots[slot_num - 1]
                if target_slot is None:
                    notice = f"Slot {slot_num} is already empty."
                    notice_style = "dim"
                else:
                    render_screen(
                        console,
                        build_save_slots_screen(
                            slots,
                            mode="load",
                            confirm_slot=slot_num,
                            notice=(
                                f"Permanently delete Slot {slot_num} "
                                f"(Day {target_slot.day}, ${target_slot.money:,})?"
                            ),
                            notice_style="bold red",
                        ),
                    )
                    confirm = prompt_choice(
                        console,
                        f"Confirm delete Slot {slot_num}? [Y/N]:",
                        ["y", "n"],
                        default="n",
                    )
                    if confirm == "y" and saves.delete_slot(slot_num):
                        notice = f"Deleted Slot {slot_num}."
                        notice_style = "yellow"
                    else:
                        notice = f"Cancelled deleting Slot {slot_num}."
                        notice_style = "dim"
            continue

        slot_num = int(cmd)
        eng = saves.load_engine(slot_num)
        if eng is None:
            notice = f"Slot {slot_num} is empty."
            notice_style = "red"
            continue
        return eng, slot_num


def _handle_save_and_quit(
    console,
    engine: ForgeEngine,
    saves: SaveSlotManager,
    current_slot: int | None,
) -> str:
    render_screen(
        console,
        build_save_slots_screen(
            saves.list_slots(),
            mode="save",
            current_slot=current_slot,
        ),
    )
    cmd = prompt_choice(
        console,
        "Save [1-3], [X] Exit (No Save), or [B] Back:",
        ["1", "2", "3", "x", "b"],
        default="b",
    )
    if cmd == "b":
        return "back"
    if cmd == "x":
        return "exit"
    saves.save_slot(int(cmd), engine)
    return "saved"


def _handle_encyclopedia(console, encyclopedia: EncyclopediaManager) -> tuple[str, str]:
    family_idx = 0
    stage_idx = 0
    while True:
        render_screen(
            console,
            build_encyclopedia_screen(encyclopedia, family_idx=family_idx, stage_idx=stage_idx),
        )
        cmd = prompt_choice(
            console,
            "Stage [1-6], [P] Prev, [X] Next, [B] Back:",
            ["1", "2", "3", "4", "5", "6", "p", "x", "b"],
            default="b",
        )
        if cmd == "b":
            return "Closed Sword Encyclopedia.", "dim"
        if cmd == "p":
            family_idx = (family_idx - 1) % len(WEAPONS)
            stage_idx = 0
        elif cmd == "x":
            family_idx = (family_idx + 1) % len(WEAPONS)
            stage_idx = 0
        else:
            stage_idx = int(cmd) - 1


def _handle_armory(console, engine: ForgeEngine) -> tuple[str, str]:
    notice = ""
    notice_style = "white"
    while True:
        render_screen(
            console,
            build_armory_screen(engine, notice=notice, notice_style=notice_style),
        )
        candidates = [
            i
            for i, b in enumerate(engine.swords)
            if passive_for_form(b.weapon_id, b.evolution_stage) is not None
        ][:6]
        valid = ["b"]
        valid.extend(str(idx) for idx in range(1, len(candidates) + 1))
        valid.extend(f"r{idx}" for idx in range(1, len(engine.installed_swords) + 1))
        cmd = prompt_choice(
            console,
            "Armory [1-6 Install / R1-R3 Retrieve / B Back]:",
            valid,
            default="b",
        )
        if cmd == "b":
            return (notice or "Reviewed Forge Armory.", notice_style if notice else "dim")
        if cmd.startswith("r"):
            res = engine.retrieve_installed_sword(int(cmd[1:]) - 1)
        else:
            sword_idx = candidates[int(cmd) - 1]
            res = engine.install_sword(sword_idx)
        notice = res.message
        notice_style = "bright_cyan" if res.ok else "red"


def _run_boss_battle(console, battle: DragonBattle) -> None:
    notice = ""
    notice_style = "white"
    while not battle.over:
        render_screen(
            console,
            build_boss_battle_screen(battle, notice=notice, notice_style=notice_style),
        )
        cmd = prompt_choice(
            console,
            "Combat [A] Attack / [B] Block / [S] Spell:",
            ["a", "b", "s"],
        )
        if cmd == "a":
            res = battle.player_attack()
        elif cmd == "b":
            res = battle.player_block()
        else:
            res = battle.player_spell()
        notice = res.message
        notice_style = (
            "bold bright_green"
            if res.player_won
            else ("bold red" if res.battle_over or not res.ok else "bright_cyan")
        )
    render_screen(
        console,
        build_boss_battle_screen(battle, notice=notice, notice_style=notice_style),
    )
    press_enter(console, "Press Enter to continue...")


def _play_run(
    console,
    history: HistoryManager,
    saves: SaveSlotManager,
    encyclopedia: EncyclopediaManager,
    loaded_engine: ForgeEngine | None = None,
    slot_id: int | None = None,
) -> None:
    if loaded_engine is None:
        render_screen(
            console,
            build_story_screen(PROLOGUE_BEAT, "Prologue", "[Enter] Light the Furnace"),
        )
        press_enter(console, "Press Enter to light the furnace...")

        engine = ForgeEngine()
        encyclopedia.record_forms(engine.seen_forms)
        _run_dragon_tutorial(console, engine)
        notice = "Press [N] to pick a sword from your Sword List!"
        notice_style = "cyan"
    else:
        engine = loaded_engine
        encyclopedia.record_forms(engine.seen_forms)
        notice = f"Resumed Slot {slot_id} (Day {engine.day})!"
        notice_style = "bold bright_cyan"

    while True:
        if engine.phase == RunPhase.DAY_SUMMARY:
            assert engine.last_day_report is not None
            render_screen(console, build_day_summary_screen(engine, engine.last_day_report))
            press_enter(console, "Press Enter to continue...")
            new_weapons = engine.advance_day()
            encyclopedia.record_forms(engine.seen_forms)
            if engine.is_finale_day:
                render_screen(console, build_day30_merchant_warning_screen())
                press_enter(console, "Press Enter to acknowledge the Merchant's warning...")
                notice = f"DAY {FINALE_DAY}: Pay ${FINALE_QUOTA:,} Tribute [T] & Equip [H] a Lv 20+ sword!"
                notice_style = "bold bright_red"
            elif engine.soul_merchant_here:
                notice = f"Day {engine.day}: Soul Merchant open all day! Press [W] anytime."
                notice_style = "bold bright_cyan"
            elif new_weapons:
                names = ", ".join(w.name for w in new_weapons)
                notice = f"Unlocked: {names}!"
                notice_style = "bold yellow"
            else:
                notice = f"Day {engine.day} begins!"
                notice_style = "cyan"
            continue

        if engine.phase == RunPhase.DRAGON_AMBUSH:
            render_screen(
                console,
                build_story_screen(
                    DRAGON_BETRAYAL_BEAT,
                    f"Day {FINALE_DAY} -- Betrayal!",
                    "[Enter] Brace Yourself!",
                ),
            )
            press_enter(console, "Press Enter to brace for Ignis-Vael's lunge...")
            survived, strongest = engine.resolve_ambush()
            if not survived:
                render_screen(
                    console,
                    build_story_screen(
                        AMBUSH_DEATH_BEAT,
                        "Ambush Failed",
                        "[Enter] Continue",
                    ),
                )
                press_enter(console, "Press Enter to continue...")
                continue

            assert strongest is not None
            render_screen(
                console,
                build_story_screen(
                    AMBUSH_SURVIVED_BEAT,
                    f"Parried with {strongest.name} (Lv {strongest.strikes})!",
                    "[Enter] Begin Boss Battle",
                ),
            )
            press_enter(console, f"Press Enter to fight Ignis-Vael with {strongest.name}...")
            battle = DragonBattle(strongest, lives=engine.lives, money=engine.money, rng=engine.rng)
            _run_boss_battle(console, battle)
            engine.finish_boss_battle(battle.player_won)
            continue

        if engine.phase in (RunPhase.VICTORY, RunPhase.GAME_OVER):
            won = engine.phase == RunPhase.VICTORY
            render_screen(console, build_end_screen(engine, won=won))
            if won:
                cmd = prompt_choice(console, "Choice [E/M]:", ["e", "m"], default="m")
                if cmd == "e":
                    engine.enter_endless()
                    encyclopedia.record_forms(engine.seen_forms)
                    notice = (
                        f"ENDLESS MODE! HP {engine.lives}/{engine.max_lives} -- "
                        "[H] Equip & [C] Confront Rival Wyrms!"
                    )
                    notice_style = "bold bright_red"
                    continue
            else:
                press_enter(console, "Press Enter to return to Main Menu...")
            history.record_run(engine)
            return

        # RunPhase.PLAYING
        render_screen(console, build_forge_screen(engine, notice=notice, notice_style=notice_style))
        if engine.endless:
            cmd = prompt_choice(
                console,
                "Action [N/S/K/T/H/C/R/A/D/M/W/U/V/I/E/Q]:",
                ["n", "s", "k", "t", "h", "c", "r", "a", "d", "m", "w", "u", "v", "i", "e", "q"],
            )
        elif engine.is_finale_day:
            cmd = prompt_choice(
                console,
                "Action [N/S/K/T/H/R/A/D/M/W/U/V/I/E/Q]:",
                ["n", "s", "k", "t", "h", "r", "a", "d", "m", "w", "u", "v", "i", "e", "q"],
            )
        else:
            cmd = prompt_choice(
                console,
                "Action [N/S/K/T/R/A/D/M/W/U/V/I/E/Q]:",
                ["n", "s", "k", "t", "r", "a", "d", "m", "w", "u", "v", "i", "e", "q"],
            )

        if cmd == "q":
            action = _handle_save_and_quit(console, engine, saves, slot_id)
            if action in ("saved", "exit"):
                return
            notice, notice_style = "Returned to Forge.", "dim"
            continue
        if cmd == "n":
            notice, notice_style = _handle_weapon_select(console, engine)
        elif cmd == "k":
            res = engine.store_blade()
            notice = res.message
            notice_style = "bright_magenta" if res.ok else "red"
        elif cmd == "s":
            res = engine.strike_blade()
            encyclopedia.record_forms(engine.seen_forms)
            notice = res.message
            if res.shattered:
                notice_style = "bold red"
                _flash_delay(console, 0.2)
            elif res.frenzy_triggered:
                notice_style = "bold bright_red"
                _flash_delay(console, 0.2)
            elif res.evolved_into:
                notice_style = "bold bright_cyan"
                _flash_delay(console, 0.15)
            elif res.outcome == StrikeOutcome.DAMAGED:
                notice_style = "dark_orange"
            elif res.outcome == StrikeOutcome.KEEP:
                notice_style = "yellow"
            elif res.outcome == StrikeOutcome.BIG_SUCCESS:
                notice_style = "bold bright_cyan"
            else:
                notice_style = "bright_green" if res.ok else "red"
        elif cmd == "t":
            notice, notice_style = _handle_tribute_select(console, engine)
        elif cmd == "h" and engine.can_equip_blade:
            notice, notice_style = _handle_equip_sword(console, engine)
        elif cmd == "c" and engine.endless:
            notice, notice_style = _handle_confront_dragon(console, engine)
        elif cmd == "r":
            res = engine.feed_relic_machine()
            notice = res.message
            notice_style = "bright_magenta" if res.ok else "red"
        elif cmd == "a":
            notice, notice_style = _handle_armory(console, engine)
        elif cmd == "d":
            encyclopedia.record_forms(engine.seen_forms)
            notice, notice_style = _handle_encyclopedia(console, encyclopedia)
        elif cmd == "m":
            notice, notice_style = _handle_relic_machine(console, engine)
            encyclopedia.record_forms(engine.seen_forms)
        elif cmd == "w":
            notice, notice_style = _handle_soul_merchant(console, engine)
            encyclopedia.record_forms(engine.seen_forms)
        elif cmd == "u":
            notice, notice_style = _handle_use_item(console, engine)
            encyclopedia.record_forms(engine.seen_forms)
        elif cmd == "v":
            render_screen(console, build_slots_screen(engine))
            prompt_choice(console, "Back [Enter/B]:", ["", "b"], default="b")
            notice, notice_style = "Reviewed forging slots.", "cyan"
        elif cmd == "i":
            notice, notice_style = _handle_inspect_relics(console, engine)
        elif cmd == "e":
            if engine.is_finale_day and not _handle_pre_tribute_equip(console, engine):
                notice = "Returned to Forge before Tribute."
                notice_style = "dim"
                continue
            engine.end_day()


def main() -> int:
    """Run the ForgeNux TUI application."""
    console = create_console()
    history = HistoryManager()
    saves = SaveSlotManager()
    encyclopedia = EncyclopediaManager()

    try:
        while True:
            render_screen(console, build_title_screen(saves.list_slots()))
            choice = prompt_choice(console, "Select [N/C/E/Q]:", ["n", "c", "e", "q"])
            if choice == "q":
                console.print("[dim]Farewell, Master Smith.[/dim]")
                return 0
            if choice == "e":
                _handle_encyclopedia(console, encyclopedia)
                continue
            if choice == "c":
                loaded = _handle_load_slot(console, saves)
                if loaded is not None:
                    eng, slot_num = loaded
                    _play_run(
                        console,
                        history,
                        saves,
                        encyclopedia,
                        loaded_engine=eng,
                        slot_id=slot_num,
                    )
                continue
            if choice == "n":
                _play_run(console, history, saves, encyclopedia)
    except EOFError:
        return 0
