"""Unit tests for atomic run-history and save-slot persistence in forge/storage.py."""

from __future__ import annotations

import io
import json
import random

from rich.console import Console

from forge.app import (
    _handle_confront_dragon,
    _handle_equip_sword,
    _handle_load_slot,
    _handle_pre_tribute_equip,
)
from forge.engine.engine import Blade, ForgeEngine
from forge.engine.items import SOUL_ITEM_BY_ID, StrikeOutcome
from forge.storage import (
    DEFAULT_SAVES_PATH,
    EncyclopediaManager,
    HistoryManager,
    SaveSlotManager,
)


def test_atomic_save_and_load_and_cap(tmp_path):
    path = tmp_path / "data" / "history.json"
    mgr = HistoryManager(path)
    assert mgr.data.runs_played == 0

    for idx in range(12):
        eng = ForgeEngine(rng=random.Random(idx))
        eng.day = (idx % 7) + 1
        eng.highest_blade_value = 100 * (idx + 1)
        eng.total_tribute_paid = 500 * (idx + 1)
        eng.swords_forged = 3
        eng.swords_shattered = 1
        if idx == 11:
            eng.dragon_slain = True
        mgr.record_run(eng)

    reloaded = HistoryManager(path)
    assert reloaded.data.runs_played == 12
    assert reloaded.data.victories == 1
    assert reloaded.data.best_day == 7
    assert reloaded.data.highest_blade_value == 1200
    assert len(reloaded.data.recent_runs) == 10  # capped at 10
    assert reloaded.data.recent_runs[0].dragon_slain is True


def test_corrupt_json_recovery(tmp_path):
    path = tmp_path / "history.json"
    path.write_text("{not valid json!!!", encoding="utf-8")
    mgr = HistoryManager(path)
    assert mgr.data.runs_played == 0
    assert mgr.data.recent_runs == []


def test_save_slots_atomic_roundtrip_and_delete(tmp_path):
    saves_path = tmp_path / "data" / "saves.json"
    saves = SaveSlotManager(saves_path)
    assert saves.list_slots() == [None, None, None]
    assert saves.has_any_save() is False

    eng = ForgeEngine(rng=random.Random(99))
    eng.day = 6
    eng.money = 420
    eng.lives = 2
    eng.endless = True
    eng.relic_swords = 3
    eng.add_relic_by_id("iron_wedge")
    eng.add_relic_by_id("merchant_signet")
    eng.permanent_slot_mods[StrikeOutcome.SUCCESS] = 2
    eng.next_strike_slot_mods[StrikeOutcome.BIG_SUCCESS] = 4
    eng.next_strike_zero_outcomes.add(StrikeOutcome.BREAK)
    eng.items.append(SOUL_ITEM_BY_ID["polish_cloth"])
    eng.swords = [
        Blade(weapon_id="branch", value=55, strikes=10, frenzy_hits=4, selected_for_tribute=True)
    ]
    eng.blade = Blade(
        weapon_id="runeblade",
        value=240,
        strikes=14,
        frenzy_hits=0,
        frenzy_remaining=3,
        horseshoe_used=True,
        blessed_tribute=True,
        phoenix_ward=True,
    )
    eng.relic_reroll_used_today = True
    eng.installed_swords = [Blade(weapon_id="longsword", value=90, strikes=12)]
    eng.seen_forms.update({"runeblade:1", "longsword:1", "branch:1"})
    eng.last_broken_blade = Blade(weapon_id="dagger", value=30, strikes=5)
    eng.tribute_carryover = 250
    eng._refresh_soul_merchant()

    slot = saves.save_slot(2, eng)
    assert slot.slot_id == 2
    assert slot.day == 6
    assert slot.money == 420
    assert saves.has_any_save() is True

    reloaded_mgr = SaveSlotManager(saves_path)
    restored = reloaded_mgr.load_engine(2, rng=random.Random(1))
    assert restored is not None
    assert restored.day == 6
    assert restored.endless is True
    assert restored.money == 420
    assert restored.lives == 2
    assert restored.relic_swords == 3
    assert [r.id for r in restored.relics] == ["iron_wedge", "merchant_signet"]
    assert restored.permanent_slot_mods[StrikeOutcome.SUCCESS] == 2
    assert restored.next_strike_slot_mods[StrikeOutcome.BIG_SUCCESS] == 4
    assert StrikeOutcome.BREAK in restored.next_strike_zero_outcomes
    assert [i.id for i in restored.items] == ["polish_cloth"]
    assert len(restored.swords) == 1 and restored.swords[0].selected_for_tribute is True
    assert restored.blade is not None
    assert restored.blade.weapon_id == "runeblade"
    assert restored.blade.frenzy_remaining == 3
    assert restored.blade.horseshoe_used is True
    assert restored.blade.blessed_tribute is True
    assert restored.blade.phoenix_ward is True
    assert restored.relic_reroll_used_today is True
    assert restored.last_broken_blade is not None
    assert restored.tribute_carryover == 250
    assert restored.soul_merchant_here is True
    assert len(restored.installed_swords) == 1
    assert restored.installed_swords[0].weapon_id == "longsword"
    assert {"runeblade:1", "longsword:1", "branch:1"}.issubset(restored.seen_forms)
    assert len(restored.soul_swords) == len(eng.soul_swords)
    assert len(restored.soul_items) == len(eng.soul_items)

    assert reloaded_mgr.delete_slot(2) is True
    assert reloaded_mgr.load_engine(2) is None
    assert reloaded_mgr.delete_slot(2) is False


def test_save_slots_corrupt_json_recovery(tmp_path):
    saves_path = tmp_path / "saves.json"
    saves_path.write_text("{corrupt save slots!!", encoding="utf-8")
    saves = SaveSlotManager(saves_path)
    assert saves.list_slots() == [None, None, None]


def test_encyclopedia_atomic_persistence_and_corrupt_recovery(tmp_path):
    dex_path = tmp_path / "data" / "encyclopedia.json"
    dex = EncyclopediaManager(dex_path)
    assert dex.total_forms() == 48
    assert dex.discovered_count() == 0

    assert dex.record_forms(["dagger:0", "dagger:1", "nail:5"]) is True
    assert dex.record_forms(["dagger:1"]) is False  # Already seen
    reloaded = EncyclopediaManager(dex_path)
    assert reloaded.discovered_count() == 3
    assert reloaded.is_seen("dagger", 0) is True
    assert reloaded.is_seen("dagger", 1) is True
    assert reloaded.is_seen("dagger", 2) is False
    assert reloaded.is_seen("nail", 5) is True

    # Corrupt file recovery
    bad_path = tmp_path / "bad_dex.json"
    bad_path.write_text("{broken json", encoding="utf-8")
    assert EncyclopediaManager(bad_path).discovered_count() == 0


def test_forgenux_data_dir_env_isolation(tmp_path, monkeypatch):
    iso_dir = tmp_path / "isolated_data"
    monkeypatch.setenv("FORGENUX_DATA_DIR", str(iso_dir))

    hist = HistoryManager()
    saves = SaveSlotManager()
    dex = EncyclopediaManager()

    assert hist.path == iso_dir / "history.json"
    assert saves.path == iso_dir / "saves.json"
    assert dex.path == iso_dir / "encyclopedia.json"

    eng = ForgeEngine(rng=random.Random(5))
    saves.save_slot(1, eng)
    dex.record_forms(eng.seen_forms)
    hist.record_run(eng)

    assert (iso_dir / "saves.json").exists()
    assert (iso_dir / "encyclopedia.json").exists()
    assert (iso_dir / "history.json").exists()
    assert saves.path != DEFAULT_SAVES_PATH


def test_legacy_save_slot_backwards_compatibility(tmp_path):
    saves_path = tmp_path / "saves.json"
    # Simulate an older v3 save missing `installed_swords` and `seen_forms`
    legacy_payload = {
        "slots": {
            "1": {
                "slot_id": 1,
                "saved_at": "2026-12-08 15:30",
                "day": 8,
                "endless": False,
                "lives": 2,
                "max_lives": 3,
                "money": 320,
                "sword_count": 2,
                "relic_count": 1,
                "active_blade_name": "Sunblade (Lv 30)",
                "engine_state": {
                    "day": 8,
                    "endless": False,
                    "phase": "PLAYING",
                    "lives": 2,
                    "max_lives": 3,
                    "money": 320,
                    "relics": ["iron_wedge"],
                    "relic_swords": 1,
                    "relic_shop": ["quench_oil"],
                    "permanent_slot_mods": {"SUCCESS": 1},
                    "items": ["quench_vial"],
                    "swords": [{"weapon_id": "dagger", "value": 45, "strikes": 12}],
                    "blade": {"weapon_id": "longsword", "value": 600, "strikes": 30},
                    "log": ["Day 8 legacy save"],
                },
            }
        }
    }
    saves_path.write_text(json.dumps(legacy_payload), encoding="utf-8")

    mgr = SaveSlotManager(saves_path)
    restored = mgr.load_engine(1, rng=random.Random(1))
    assert restored is not None
    assert restored.day == 8
    assert restored.money == 320
    assert restored.lives == 2
    assert restored.installed_swords == []
    assert restored.tribute_carryover == 0
    assert restored.relic_reroll_used_today is False
    assert restored.blade is not None and restored.blade.blessed_tribute is False and restored.blade.phoenix_ward is False
    assert [r.id for r in restored.relics] == ["iron_wedge"]
    assert restored.blade is not None and restored.blade.strikes == 30
    assert {"dagger:1", "longsword:3"}.issubset(restored.seen_forms)


def test_load_slot_delete_requires_confirmation(tmp_path, monkeypatch):
    saves = SaveSlotManager(tmp_path / "saves.json")
    eng = ForgeEngine(rng=random.Random(3))
    eng.day = 4
    eng.money = 123
    saves.save_slot(1, eng)

    def _run_inputs(answers: list[str]) -> tuple[list[str], str]:
        out = io.StringIO()
        con = Console(file=out, width=75, height=35, force_terminal=False, color_system=None)
        prompts: list[str] = []
        it = iter(answers)

        def fake_input(prompt: str = "") -> str:
            prompts.append(prompt)
            return next(it)

        monkeypatch.setattr(con, "input", fake_input)
        assert _handle_load_slot(con, saves) is None
        return prompts, out.getvalue()

    # Empty slot (2) reports already empty without prompting for Y/N
    prompts_empty, output_empty = _run_inputs(["d", "2", "b"])
    assert not any("Confirm delete" in p for p in prompts_empty)
    assert "Slot 2 is already empty." in output_empty
    assert saves.load_engine(1) is not None

    # Occupied slot (1): cancelling via 'n' or blank Enter keeps the save intact
    prompts_cancel, output_cancel = _run_inputs(["d", "1", "n", "d", "1", "", "b"])
    assert sum("Confirm delete Slot 1?" in p for p in prompts_cancel) == 2
    assert "Cancelled deleting Slot 1." in output_cancel
    assert saves.load_engine(1) is not None

    # Confirming with 'y' deletes the save slot
    prompts_confirm, output_confirm = _run_inputs(["d", "1", "y", "b"])
    assert any("Confirm delete Slot 1?" in p for p in prompts_confirm)
    assert "Deleted Slot 1." in output_confirm
    assert saves.load_engine(1) is None


def test_day_30_equipped_blade_save_roundtrip_and_pre_tribute_flow(tmp_path, monkeypatch):
    saves = SaveSlotManager(tmp_path / "saves.json")
    eng = ForgeEngine(rng=random.Random(9))
    eng.day = 30
    eng.swords = [
        Blade(weapon_id="runeblade", value=55000, strikes=40, selected_for_tribute=True),
        Blade(weapon_id="shard", value=700, strikes=50, selected_for_tribute=False),
    ]
    assert eng.equip_blade_at(1).ok
    saves.save_slot(1, eng)

    restored = saves.load_engine(1, rng=random.Random(9))
    assert restored is not None
    assert restored.equipped_blade is not None
    assert restored.equipped_blade.weapon_id == "shard"
    assert restored.equipped_blade.strikes == 50

    # Test interactive pre-tribute equip flow: cancel vs equip & confirm
    eng_ui = ForgeEngine(rng=random.Random(10))
    eng_ui.day = 30
    eng_ui.swords = [
        Blade(weapon_id="runeblade", value=55000, strikes=40, selected_for_tribute=True),
        Blade(weapon_id="longsword", value=400, strikes=25, selected_for_tribute=True),
    ]

    def _run_pre_tribute(answers: list[str]) -> bool:
        out = io.StringIO()
        con = Console(file=out, width=75, height=35, force_terminal=False, color_system=None)
        it = iter(answers)
        monkeypatch.setattr(con, "input", lambda prompt="": next(it))
        return _handle_pre_tribute_equip(con, eng_ui)

    # Cancelling via [B] returns False and leaves day active
    assert _run_pre_tribute(["b"]) is False
    assert eng_ui.equipped_blade is None

    # Equipping via [H] screen then confirming via pre-tribute [2, e] protects longsword and confirms
    out_h = io.StringIO()
    con_h = Console(file=out_h, width=75, height=35, force_terminal=False, color_system=None)
    it_h = iter(["2", "0", "b"])
    monkeypatch.setattr(con_h, "input", lambda prompt="": next(it_h))
    msg_h, _ = _handle_equip_sword(con_h, eng_ui)
    assert "Unequipped" in msg_h

    assert _run_pre_tribute(["2", "e"]) is True
    assert eng_ui.equipped_blade is eng_ui.swords[1]
    assert eng_ui.swords[1].selected_for_tribute is False


def test_endless_confront_dragon_flow_and_persistence(tmp_path, monkeypatch):
    saves = SaveSlotManager(tmp_path / "saves.json")
    eng = ForgeEngine(rng=random.Random(15))
    eng.day = 30
    eng.finish_boss_battle(True)
    eng.enter_endless()
    eng.swords = [Blade(weapon_id="greatsword", value=5000, strikes=80)]
    assert eng.equip_blade_at(0).ok

    # Cancel confront via 'b'
    out_cancel = io.StringIO()
    con_cancel = Console(file=out_cancel, width=75, height=35, force_terminal=False, color_system=None)
    it_cancel = iter(["b"])
    monkeypatch.setattr(con_cancel, "input", lambda prompt="": next(it_cancel))
    msg_c, _ = _handle_confront_dragon(con_cancel, eng)
    assert "Returned to Forge" in msg_c
    assert eng.dragons_slain == 1

    # Confirm confront [c] and fight until Greatsword Cataclysm Cleave defeats Ashen Wyrm
    out_fight = io.StringIO()
    con_fight = Console(file=out_fight, width=75, height=35, force_terminal=False, color_system=None)
    # 'c' starts fight; spell -> attack -> block -> attack -> attack finishes 550 HP
    inputs = iter(["c", "s", "a", "b", "a", "a", "a", ""])
    monkeypatch.setattr(con_fight, "input", lambda prompt="": next(inputs, "a"))
    msg_f, _ = _handle_confront_dragon(con_fight, eng)
    assert "Ashen Wyrm" in msg_f
    assert eng.dragons_slain == 2

    saves.save_slot(1, eng)
    restored = saves.load_engine(1, rng=random.Random(15))
    assert restored is not None
    assert restored.dragons_slain == 2
    assert restored.dragon_bounty_claimed_today is True
    assert restored.equipped_blade is not None
