"""Unit tests for the pure Day 30 Boss Battle and weapon combat scaling/spells."""

from __future__ import annotations

import random

from forge.engine.combat import (
    AMBUSH_MIN_STRIKES,
    DragonBattle,
    DragonIntent,
    can_survive_ambush,
    compute_combat_stats,
)
from forge.engine.engine import Blade
from forge.engine.weapons import STAGE_PASSIVES, WEAPONS, passive_for_form


def test_ambush_threshold_and_stage_passives_catalog():
    assert AMBUSH_MIN_STRIKES == 20
    assert len(STAGE_PASSIVES) == 16
    assert can_survive_ambush(None) is False
    assert can_survive_ambush(Blade(weapon_id="dagger", value=50, strikes=19)) is False
    assert can_survive_ambush(Blade(weapon_id="dagger", value=50, strikes=20)) is True

    # Each weapon family has 2 stage-exact passives and 0..5 unique Form 6/6 spell
    for bp in WEAPONS:
        assert bp.spell_name
        assert bp.spell_desc
        stage_hits = [st for st in range(6) if passive_for_form(bp.id, st) is not None]
        assert len(stage_hits) == 2


def test_attack_block_and_spell_gating():
    low = Blade(weapon_id="longsword", value=400, strikes=25)
    high = Blade(weapon_id="greatsword", value=12000, strikes=50)
    s_low = compute_combat_stats(low)
    s_high = compute_combat_stats(high)
    assert s_low.has_spell is False
    assert s_high.has_spell is True
    assert s_high.atk > s_low.atk

    # Non-apex sword cannot cast Spell
    b_low = DragonBattle(low, lives=3, money=100, rng=random.Random(1))
    res_no_spell = b_low.player_spell()
    assert res_no_spell.ok is False

    # Blocking still takes reduced chip damage >= 4, scaled by sword BLK
    b_low.next_intent = DragonIntent.CINDER_BREATH
    b_low.next_intent_dmg = 60
    res_blk = b_low.player_block()
    assert res_blk.ok is True
    assert res_blk.dragon_dmg_dealt == max(4, 60 - s_low.blk)
    assert b_low.player_hp == b_low.player_max_hp - res_blk.dragon_dmg_dealt


def test_all_8_apex_spells_and_battle_outcomes():
    for bp in WEAPONS:
        apex = Blade(weapon_id=bp.id, value=25000, strikes=50)
        battle = DragonBattle(apex, lives=3, money=800, rng=random.Random(7))
        battle.player_hp = 80  # leave room for heal spells
        battle.next_intent = DragonIntent.TAIL_SMASH
        battle.next_intent_dmg = 40

        res_sp = battle.player_spell()
        assert res_sp.ok is True
        assert res_sp.player_dmg_dealt > 0
        assert battle.spell_cd == battle.stats.spell_cooldown

        # Cannot recast while on cooldown
        assert battle.player_spell().ok is False

        if bp.id == "runeblade":
            assert res_sp.dragon_dmg_dealt == 0  # Stunned Ignis-Vael
        if bp.id in ("branch", "longsword", "nail"):
            assert res_sp.healed > 0

        # Tactical Attack / Block / Spell finish from full HP wins cleanly for every Lv 50 Apex blade
        battle.player_hp = battle.player_max_hp
        while not battle.over:
            if battle.spell_cd == 0:
                battle.player_spell()
            elif battle.next_intent in (DragonIntent.CINDER_BREATH, DragonIntent.TAIL_SMASH):
                battle.player_block()
            else:
                battle.player_attack()
        assert battle.player_won is True
        assert battle.dragon_hp == 0

    # Losing HP drops player to GAME_OVER
    weak_battle = DragonBattle(
        Blade(weapon_id="dagger", value=200, strikes=20),
        lives=1,
        money=0,
        rng=random.Random(2),
    )
    weak_battle.player_hp = 10
    weak_battle.next_intent = DragonIntent.CINDER_BREATH
    weak_battle.next_intent_dmg = 55
    res_die = weak_battle.player_attack()
    assert res_die.battle_over is True
    assert res_die.player_won is False
