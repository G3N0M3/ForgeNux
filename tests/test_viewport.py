"""Viewport bounds verification: every ForgeNux screen fits <= 75 cols x <= 35 lines."""

from __future__ import annotations

from pathlib import Path
import io
import random
import tomllib

from rich.cells import cell_len
from rich.console import Console

from forge import __version__

from forge.engine.combat import DragonBattle
from forge.engine.engine import FINALE_DAY, Blade, ForgeEngine
from forge.engine.items import SOUL_ITEM_BY_ID, SOUL_ITEMS, ItemKind
from forge.engine.relics import RELICS
from forge.engine.story import (
    AMBUSH_SURVIVED_BEAT,
    DRAGON_BETRAYAL_BEAT,
    FINALE_INTRO_BEAT,
    PROLOGUE_BEAT,
)
from forge.engine.weapons import WEAPONS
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
    build_history_screen,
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
from forge.ui.viewport import VIEWPORT_HEIGHT, VIEWPORT_WIDTH, measure_renderables, render_screen


def _assert_fits_viewport(
    renderables,
    label: str,
    max_lines: int = VIEWPORT_HEIGHT - 2,
) -> None:
    line_count, max_width, lines = measure_renderables(renderables, width=VIEWPORT_WIDTH)
    assert max_width <= VIEWPORT_WIDTH, (
        f"{label} exceeded width {VIEWPORT_WIDTH}: got {max_width}\n" + "\n".join(lines)
    )
    assert line_count <= max_lines, (
        f"{label} exceeded height {max_lines}: got {line_count}\n" + "\n".join(lines)
    )
    for line in lines:
        assert cell_len(line) <= VIEWPORT_WIDTH
        assert all(cell_len(ch) <= 1 for ch in line), f"Double-width char in {label}: {line!r}"


def test_title_and_save_slot_viewports(tmp_path):
    pyproject = tomllib.loads(
        (Path(__file__).resolve().parents[1] / "pyproject.toml").read_text(encoding="utf-8")
    )
    assert pyproject["project"]["version"] == __version__

    saves = SaveSlotManager(tmp_path / "saves.json")
    mgr = HistoryManager(tmp_path / "history.json")
    title_empty = build_title_screen(saves.list_slots())
    _assert_fits_viewport(title_empty, "Title empty")
    assert f"v{__version__}" in "\n".join(measure_renderables(title_empty, width=VIEWPORT_WIDTH)[2])
    _assert_fits_viewport(build_save_slots_screen(saves.list_slots(), mode="load"), "Save slots load empty")
    _assert_fits_viewport(build_save_slots_screen(saves.list_slots(), mode="save"), "Save slots save empty")
    _assert_fits_viewport(build_history_screen(mgr.data), "History empty")

    for i in range(10):
        eng = ForgeEngine(rng=random.Random(i))
        eng.day = 7
        eng.dragon_slain = i % 2 == 0
        eng.highest_blade_value = 9999
        eng.total_tribute_paid = 15000
        mgr.record_run(eng)
        if i < 3:
            eng.blade = Blade(weapon_id="runeblade", value=500, strikes=12)
            saves.save_slot(i + 1, eng)

    _assert_fits_viewport(build_title_screen(saves.list_slots()), "Title populated")
    _assert_fits_viewport(build_save_slots_screen(saves.list_slots(), mode="load"), "Save slots load full")
    _assert_fits_viewport(
        build_save_slots_screen(
            saves.list_slots(),
            mode="load",
            confirm_slot=2,
            notice="Permanently delete Slot 2 (Day 7, $40)?",
            notice_style="bold red",
        ),
        "Save slots delete confirm",
    )
    _assert_fits_viewport(
        build_save_slots_screen(saves.list_slots(), mode="save", current_slot=2),
        "Save slots save full",
    )
    _assert_fits_viewport(build_history_screen(mgr.data), "History 10 runs")


def test_forge_viewports_all_states():
    eng = ForgeEngine(rng=random.Random(42))
    empty_renderables = build_forge_screen(eng, "Empty anvil")
    _assert_fits_viewport(empty_renderables, "Forge empty")
    # Rule (1): No probability percentages shown when no sword is on anvil
    _, _, empty_lines = measure_renderables(empty_renderables, width=VIEWPORT_WIDTH)
    empty_text = "\n".join(empty_lines)
    assert "FORGENUX" in empty_text
    assert "%" not in empty_text

    eng.swords = [
        Blade(weapon_id="dagger", value=15, strikes=0),
        Blade(weapon_id="longsword", value=25, strikes=0),
    ]
    eng.start_blade(0)
    active_renderables = build_forge_screen(eng, "Stage 1 blade")
    _assert_fits_viewport(active_renderables, "Forge stage 1")
    # Rule (2): No numeric slot counts shown on Forge screen (symbols + % only)
    _, _, active_lines = measure_renderables(active_renderables, width=VIEWPORT_WIDTH)
    active_text = "\n".join(active_lines)
    assert "[30s]" not in active_text
    assert "BRK:0%" in active_text

    for stage_strikes in (10, 20, 30, 40, 50):
        assert eng.blade is not None
        eng.blade.strikes = stage_strikes
        eng.blade.value = 100 * stage_strikes
        _assert_fits_viewport(
            build_forge_screen(eng, f"Evolved to {eng.blade.name}"),
            f"Forge strikes {stage_strikes}",
        )

    # Test all 8 weapon families at Apex Stage 6 (Lv 50)
    for bp in WEAPONS:
        eng.blade = Blade(weapon_id=bp.id, value=2500, strikes=50)
        _assert_fits_viewport(
            build_forge_screen(eng, f"{bp.name} Apex"),
            f"Forge {bp.id} stage 6",
        )

    # Simulate Frenzy + 8/8 relics + Day 30 Finale
    eng.day = FINALE_DAY
    for r in RELICS[:8]:
        eng.add_relic_by_id(r.id)
    assert eng.blade is not None
    eng.blade.strikes = 10
    eng.blade.frenzy_hits = 0
    eng.blade.frenzy_remaining = 5
    eng.blade.value = 26000
    _assert_fits_viewport(
        build_forge_screen(eng, "FRENZY triggered on Day 30 Finale!", "bold bright_red"),
        "Forge Day 30 Frenzy + 8 relics",
    )
    eng.remove_relic(0)
    eng.add_relic_by_id("lucky_horseshoe")
    eng.blade.blessed_tribute = True
    eng.blade.phoenix_ward = True
    eng.items.extend([SOUL_ITEM_BY_ID["quench_vial"], SOUL_ITEM_BY_ID["quench_vial"]])
    eng.use_item_by_id("quench_vial")  # primes [BUFF] while leaving 1 copy held
    eng.items.append(SOUL_ITEM_BY_ID["quench_vial"])  # 2 stacked copies in Forge TUI
    buffed_screen = build_forge_screen(eng)
    _assert_fits_viewport(buffed_screen, "Forge Oil + Shoe + Ward + Buff + Stacked Items")
    buffed_text = "\n".join(measure_renderables(buffed_screen, width=VIEWPORT_WIDTH)[2])
    assert "[OIL:RDY]" in buffed_text
    assert "[SHOE:RDY]" in buffed_text
    assert "[WARD]" in buffed_text
    assert "[BLESSED]" in buffed_text
    assert "[BUFF]" in buffed_text
    assert "Quench Vial x2" in buffed_text
    assert "..." not in buffed_text
    eng.blade.blessed_tribute = False
    eng.blade.phoenix_ward = False

    # Installed swords Armory row on Forge screen
    eng.installed_swords = [
        Blade(weapon_id="dagger", value=60, strikes=12),
        Blade(weapon_id="longsword", value=80, strikes=12),
    ]
    _assert_fits_viewport(build_forge_screen(eng), "Forge with installed swords")
    eng.installed_swords = []

    # Test 2-relic detailed mode (short_desc shown directly in main Forge UI)
    eng_two = ForgeEngine(rng=random.Random(12))
    eng_two.add_relic_by_id("quench_oil")
    eng_two.add_relic_by_id("lucky_horseshoe")
    eng_two.start_blade(0)
    two_screen = build_forge_screen(eng_two)
    _assert_fits_viewport(two_screen, "Forge 2 relics detailed")
    two_text = "\n".join(measure_renderables(two_screen, width=VIEWPORT_WIDTH)[2])
    assert "Horseshoe [RDY]" in two_text
    assert "Save 1 break/day" in two_text
    assert "..." not in two_text

    eng.quench_used_today = True
    used_screen = build_forge_screen(eng)
    _assert_fits_viewport(used_screen, "Forge Quench Oil used")
    _, _, used_lines = measure_renderables(used_screen, width=VIEWPORT_WIDTH)
    assert "[OIL:USED]" in "\n".join(used_lines)
    eng.quench_used_today = False

    # Empty anvil with Soul Mender ready to revive
    eng.last_broken_blade = eng.blade.clone()
    eng.blade = None
    eng.swords = []
    eng.items.append(SOUL_ITEM_BY_ID["soul_mender"])
    _assert_fits_viewport(
        build_forge_screen(eng, "BREAK! Sword shattered!", "bold red"),
        "Forge 0 swords + Soul Mender hint",
    )

    for idx, (zone, title, l1, l2) in enumerate(DRAGON_TUTORIAL_STEPS, start=1):
        _assert_fits_viewport(
            build_forge_screen(
                eng,
                notice="Ignis-Vael's Forging Briefing",
                notice_style="bold yellow",
                highlight_zone=zone,
                dragon_tip=(title, l1, l2),
            ),
            f"Dragon tutorial step {idx} ({zone})",
        )


def test_secondary_screens_viewports(tmp_path):
    eng = ForgeEngine(rng=random.Random(7))
    eng.day = 5
    eng.money = 350
    eng.relic_swords = 5
    for r in RELICS[:8]:
        eng.add_relic_by_id(r.id)
    eng.items.extend(SOUL_ITEMS[:4])

    _assert_fits_viewport(build_weapon_select_screen(eng), "Weapon select")
    eng.swords = [
        Blade(
            weapon_id=WEAPONS[i % len(WEAPONS)].id,
            value=120 + i * 30,
            strikes=i * 4,
            frenzy_hits=i % 10,
            selected_for_tribute=(i % 2 == 0),
        )
        for i in range(12)
    ]
    _assert_fits_viewport(build_weapon_select_screen(eng, page=0), "Weapon select 12 p0")
    _assert_fits_viewport(build_weapon_select_screen(eng, page=1), "Weapon select 12 p1")
    _assert_fits_viewport(build_tribute_screen(eng, page=0), "Tribute select 12 p0")
    _assert_fits_viewport(build_tribute_screen(eng, page=1), "Tribute select 12 p1")
    eng_empty = ForgeEngine(rng=random.Random(8))
    eng_empty.swords = []
    _assert_fits_viewport(build_weapon_select_screen(eng_empty), "Weapon select empty")
    _assert_fits_viewport(build_tribute_screen(eng_empty), "Tribute select empty")

    _assert_fits_viewport(build_relic_machine_screen(eng), "Relic machine 8/8")
    eng.relics = list(RELICS[:4])
    eng.add_relic_by_id("reroll_gear")
    rm_screen = build_relic_machine_screen(eng)
    _assert_fits_viewport(rm_screen, "Relic machine open + reroll gear")
    assert "[F] Refresh Stock" in "\n".join(measure_renderables(rm_screen, width=VIEWPORT_WIDTH)[2])

    _assert_fits_viewport(build_relic_inspect_screen(eng), "Relic inspect 4")
    eng.relics = list(RELICS[:8])
    _assert_fits_viewport(build_relic_inspect_screen(eng), "Relic inspect 8/8")

    _assert_fits_viewport(build_item_use_screen(eng), "Item use screen")
    eng_items = ForgeEngine(rng=random.Random(13))
    eng_items.items = [
        it
        for it in SOUL_ITEMS
        if it.kind in (ItemKind.CONSUMABLE_SLOT, ItemKind.BLADE_BUFF, ItemKind.REVIVE_BLADE)
    ][:12]
    assert len(eng_items.items) == 12
    p0 = build_item_use_screen(eng_items, page=0)
    p1 = build_item_use_screen(eng_items, page=1)
    _assert_fits_viewport(p0, "Item use screen 12 p0")
    _assert_fits_viewport(p1, "Item use screen 12 p1")
    assert "Pg 1/2" in "\n".join(measure_renderables(p0, width=VIEWPORT_WIDTH)[2])
    assert "Pg 2/2" in "\n".join(measure_renderables(p1, width=VIEWPORT_WIDTH)[2])
    _assert_fits_viewport(build_slots_screen(eng), "Slots screen empty")
    eng.swords = [Blade(weapon_id="longsword", value=25, strikes=0)]
    eng.start_blade(0)
    _assert_fits_viewport(build_slots_screen(eng), "Slots screen active")

    eng.day = 3
    eng._refresh_soul_merchant()
    _assert_fits_viewport(build_forge_screen(eng), "Forge Day 3 Soul Merchant active")
    _, _, forge_lines = measure_renderables(build_forge_screen(eng), width=VIEWPORT_WIDTH)
    assert "[W] Soul!" in "\n".join(forge_lines)

    _assert_fits_viewport(build_soul_merchant_screen(eng, "Welcome!"), "Soul merchant")

    for day in (1, 2, 5, 15, 25, 29):
        eng_d = ForgeEngine(rng=random.Random(day))
        eng_d.day = day
        if day % 2 == 0 or day == 29:
            eng_d.swords = [
                Blade(
                    weapon_id="runeblade",
                    value=eng_d.current_quota + 20,
                    strikes=10,
                    selected_for_tribute=True,
                )
            ]
        rep_d = eng_d.end_day()
        _assert_fits_viewport(build_day_summary_screen(eng_d, rep_d), f"Day {day} summary")

    _assert_fits_viewport(
        build_story_screen(PROLOGUE_BEAT, "Prologue", "[Enter] Light the Furnace"),
        "Story prologue",
    )
    _assert_fits_viewport(
        build_story_screen(FINALE_INTRO_BEAT, f"Day {FINALE_DAY} -- Finale", "[Enter] Face Ignis-Vael"),
        "Story finale intro",
    )

    eng.day = FINALE_DAY
    eng.endless = False
    _assert_fits_viewport(build_end_screen(eng, won=True), "Victory screen")
    _assert_fits_viewport(build_end_screen(eng, won=False), "Day 30 Game over screen")
    eng.day = 3
    _assert_fits_viewport(build_end_screen(eng, won=False), "Tax Game over screen")

    # Armory, Day 30 Warning, Boss Battle, and Sword Encyclopedia viewports
    eng.installed_swords = [
        Blade(weapon_id="dagger", value=60, strikes=10),
        Blade(weapon_id="longsword", value=90, strikes=10),
        Blade(weapon_id="nail", value=120, strikes=20),
    ]
    _assert_fits_viewport(build_armory_screen(eng, "Armory 3/3"), "Armory full")
    _assert_fits_viewport(build_day30_merchant_warning_screen(), "Day 30 Merchant Warning")

    # Day 30 Forge (unequipped + equipped + full Armory) and Equip Sword screens
    eng_d30 = ForgeEngine(rng=random.Random(30))
    eng_d30.day = FINALE_DAY
    for r in RELICS[:8]:
        eng_d30.add_relic_by_id(r.id)
    eng_d30.installed_swords = [
        Blade(weapon_id="dagger", value=60, strikes=10),
        Blade(weapon_id="longsword", value=90, strikes=10),
        Blade(weapon_id="nail", value=120, strikes=20),
    ]
    eng_d30.swords = [
        Blade(weapon_id="runeblade", value=55000, strikes=40, selected_for_tribute=True),
        Blade(weapon_id="shard", value=900, strikes=50, selected_for_tribute=False),
    ]
    eng_d30.start_blade(1)
    forge_d30_un = build_forge_screen(eng_d30)
    _assert_fits_viewport(forge_d30_un, "Forge Day 30 unequipped")
    assert "[H] Equip" in "\n".join(measure_renderables(forge_d30_un, width=VIEWPORT_WIDTH)[2])
    assert eng_d30.equip_blade_at(0).ok
    forge_d30_eq = build_forge_screen(eng_d30)
    _assert_fits_viewport(forge_d30_eq, "Forge Day 30 equipped + full armory")
    assert "[EQUIPPED]" in "\n".join(measure_renderables(forge_d30_eq, width=VIEWPORT_WIDTH)[2])
    _assert_fits_viewport(build_tribute_screen(eng_d30), "Tribute Day 30 with EQP")
    _assert_fits_viewport(build_equip_sword_screen(eng_d30, pre_tribute=False), "Equip sword screen")
    _assert_fits_viewport(build_equip_sword_screen(eng_d30, pre_tribute=True), "Pre-tribute equip screen")
    _assert_fits_viewport(
        build_equip_sword_screen(ForgeEngine(rng=random.Random(31)), pre_tribute=True),
        "Pre-tribute equip empty",
    )
    _assert_fits_viewport(
        build_story_screen(DRAGON_BETRAYAL_BEAT, "Day 30 -- Betrayal!", "[Enter] Brace!"),
        "Dragon Betrayal beat",
    )
    _assert_fits_viewport(
        build_story_screen(AMBUSH_SURVIVED_BEAT, "Parried!", "[Enter] Battle"),
        "Ambush Survived beat",
    )
    apex_blade = Blade(weapon_id="runeblade", value=35000, strikes=50)
    battle = DragonBattle(apex_blade, lives=3, money=500, rng=random.Random(3))
    _assert_fits_viewport(build_boss_battle_screen(battle), "Boss battle start")
    battle.player_spell()
    _assert_fits_viewport(build_boss_battle_screen(battle, "Wyrmbane Nova!"), "Boss battle after spell")

    # Every weapon's Form 6/6 Spell description must appear unclipped both when READY and during Cooldown
    for bp in WEAPONS:
        w_blade = Blade(weapon_id=bp.id, value=35000, strikes=50)
        b_test = DragonBattle(w_blade, lives=3, money=1000, rng=random.Random(4))
        ready_screen = build_boss_battle_screen(b_test)
        _assert_fits_viewport(ready_screen, f"Battle ready spell {bp.id}")
        ready_text = "\n".join(measure_renderables(ready_screen, width=VIEWPORT_WIDTH)[2])
        assert bp.spell_desc in ready_text

        b_test.spell_cd = max(1, bp.spell_cooldown)
        cd_screen = build_boss_battle_screen(b_test)
        _assert_fits_viewport(cd_screen, f"Battle cooldown spell {bp.id}")
        cd_text = "\n".join(measure_renderables(cd_screen, width=VIEWPORT_WIDTH)[2])
        assert f"Cooldown: {b_test.spell_cd}" in cd_text
        assert bp.spell_desc in cd_text

    # Endless Mode Forge & Confront screens fit viewport cleanly
    eng_end = ForgeEngine(rng=random.Random(32))
    eng_end.day = FINALE_DAY
    eng_end.enter_endless()
    for r in RELICS[:8]:
        eng_end.add_relic_by_id(r.id)
    eng_end.installed_swords = [
        Blade(weapon_id="dagger", value=60, strikes=10),
        Blade(weapon_id="longsword", value=90, strikes=10),
        Blade(weapon_id="nail", value=120, strikes=20),
    ]
    eng_end.swords = [Blade(weapon_id="shard", value=1200, strikes=50)]
    forge_end_un = build_forge_screen(eng_end)
    _assert_fits_viewport(forge_end_un, "Forge Endless unequipped")
    assert "[C] Dragon" in "\n".join(measure_renderables(forge_end_un, width=VIEWPORT_WIDTH)[2])
    assert eng_end.equip_blade_at(0).ok
    _assert_fits_viewport(build_forge_screen(eng_end), "Forge Endless equipped + full armory")
    _assert_fits_viewport(build_equip_sword_screen(eng_end, confront=True), "Confront Dragon screen")
    end_battle = DragonBattle(
        eng_end.equipped_blade,
        lives=3,
        money=1000,
        rng=random.Random(5),
        dragon_name="Ashen Wyrm",
        dragon_max_hp=550,
        damage_mult=1.1,
    )
    _assert_fits_viewport(build_boss_battle_screen(end_battle), "Endless dragon battle")

    dex = EncyclopediaManager(tmp_path / "dex.json")
    _assert_fits_viewport(build_encyclopedia_screen(dex, 0, 0), "Encyclopedia empty")
    dex.record_forms([f"{bp.id}:{st}" for bp in WEAPONS for st in range(6)])
    for f_idx, bp in enumerate(WEAPONS):
        for st in (0, 1, 4, 5):
            screen = build_encyclopedia_screen(dex, family_idx=f_idx, stage_idx=st)
            _assert_fits_viewport(screen, f"Encyclopedia {bp.id} st {st}")
            rendered = "\n".join(measure_renderables(screen, width=VIEWPORT_WIDTH)[2])
            assert bp.evolutions[st] in rendered


def test_descriptions_unclipped_in_merchant_and_relic_inspect():
    eng = ForgeEngine(rng=random.Random(11))
    eng.day = 3
    eng.money = 999
    # Check all 30 item descriptions appear verbatim on Soul Merchant screen
    for batch_start in range(0, len(SOUL_ITEMS), 4):
        batch = SOUL_ITEMS[batch_start : batch_start + 4]
        eng.soul_swords = [(WEAPONS[0], 30), (WEAPONS[1], 45)]
        eng.soul_items = list(batch)
        renderables = build_soul_merchant_screen(eng)
        _assert_fits_viewport(renderables, f"Soul merchant batch {batch_start}")
        _, _, lines = measure_renderables(renderables, width=VIEWPORT_WIDTH)
        rendered = "\n".join(lines)
        for item in batch:
            assert item.description in rendered

    # Check all relic descriptions appear verbatim on Relic Inspect screen
    for batch_start in range(0, len(RELICS), 8):
        eng.relics = list(RELICS[batch_start : batch_start + 8])
        renderables = build_relic_inspect_screen(eng)
        _assert_fits_viewport(renderables, f"Relic inspect batch {batch_start}")
        _, _, lines = measure_renderables(renderables, width=VIEWPORT_WIDTH)
        rendered = "\n".join(lines)
        for rel in eng.relics:
            assert rel.description in rendered


def test_render_screen_prints_only_once_and_not_to_stdout(capsys, tmp_path):
    saves = SaveSlotManager(tmp_path / "saves.json")
    title = build_title_screen(saves.list_slots())

    measure_renderables(title, width=VIEWPORT_WIDTH)
    captured = capsys.readouterr()
    assert captured.out == ""

    out_buf = io.StringIO()
    con = Console(file=out_buf, width=VIEWPORT_WIDTH, height=VIEWPORT_HEIGHT, soft_wrap=False)
    render_screen(con, title, reserve_prompt_lines=2)
    captured = capsys.readouterr()
    assert captured.out == ""
    rendered = out_buf.getvalue()
    assert rendered.count("Blacksmith's Contract") == 1
