"""Unit tests for ForgeNux v2 pure deterministic engine."""

from __future__ import annotations

import random

from forge.engine.engine import (
    BASE_SLOTS,
    DAILY_QUOTAS,
    FINALE_DAY,
    FINALE_QUOTA,
    MAX_INSTALLED_SWORDS,
    MAX_LIVES,
    MAX_RELICS,
    Blade,
    ForgeEngine,
    RunPhase,
    quota_for_day,
)
from forge.engine.items import OUTCOME_ORDER, SOUL_ITEM_BY_ID, SOUL_ITEMS, StrikeOutcome
from forge.engine.relics import RELIC_BY_ID
from forge.engine.weapons import WEAPONS_BY_ID, grade_for_strikes


class _StubRng(random.Random):
    """Deterministic RNG stub allowing exact outcome selection in tests."""

    def __init__(self, forced_outcome: StrikeOutcome = StrikeOutcome.SUCCESS) -> None:
        super().__init__(0)
        self.forced_outcome = forced_outcome

    def choice(self, seq):
        return seq[0]

    def random(self) -> float:
        return 0.99

    def choices(self, population, weights=None, k=1):
        if list(population) == list(OUTCOME_ORDER):
            return [self.forced_outcome]
        return [population[0] for _ in range(k)]

    def sample(self, population, k, *, counts=None):
        return list(population)[:k]


def test_base_slots_order_and_probabilities():
    assert BASE_SLOTS[StrikeOutcome.BREAK] == 9
    assert BASE_SLOTS[StrikeOutcome.DAMAGED] == 3
    assert BASE_SLOTS[StrikeOutcome.KEEP] == 5
    assert BASE_SLOTS[StrikeOutcome.SUCCESS] == 11
    assert BASE_SLOTS[StrikeOutcome.BIG_SUCCESS] == 2

    eng = ForgeEngine(rng=_StubRng())
    assert len(eng.relic_shop) == 3
    assert all(r.sword_cost == 1 for r in eng.relic_shop)
    eng.swords = [Blade(weapon_id="longsword", value=25, strikes=0)]
    empty_rows = eng.slot_breakdown()
    assert len(empty_rows) == 5

    eng.start_blade(0)
    active_rows = eng.slot_breakdown()
    assert len(active_rows) == 5
    prev_lv0 = eng.preview_strike()
    assert prev_lv0 is not None
    assert prev_lv0.slots == BASE_SLOTS
    assert abs(sum(prev_lv0.probabilities.values()) - 1.0) < 1e-9
    # At Lv 0: BREAK and DAMAGED start at 0%
    assert prev_lv0.probabilities[StrikeOutcome.BREAK] == 0.0
    assert prev_lv0.probabilities[StrikeOutcome.DAMAGED] == 0.0

    # At Lv 10 (Longsword break_rate_mult=1.0): exact raw slot ratios (9/3/5/11/2)
    assert eng.blade is not None
    eng.blade.strikes = 10
    prev_lv10 = eng.preview_strike()
    assert prev_lv10 is not None
    assert abs(prev_lv10.probabilities[StrikeOutcome.BREAK] - (9 / 30)) < 1e-9
    assert abs(prev_lv10.probabilities[StrikeOutcome.DAMAGED] - (3 / 30)) < 1e-9
    assert abs(prev_lv10.probabilities[StrikeOutcome.KEEP] - (5 / 30)) < 1e-9
    assert abs(prev_lv10.probabilities[StrikeOutcome.SUCCESS] - (11 / 30)) < 1e-9
    assert abs(prev_lv10.probabilities[StrikeOutcome.BIG_SUCCESS] - (2 / 30)) < 1e-9

    # P(BREAK) strictly increases with strike level
    probs_break = []
    for lv in (0, 1, 5, 10, 20):
        eng.blade.strikes = lv
        p = eng.preview_strike()
        assert p is not None
        probs_break.append(p.probabilities[StrikeOutcome.BREAK])
    assert probs_break == sorted(probs_break) and len(set(probs_break)) == 5


def test_five_consequences_and_damaged_reduces_break_prob():
    rng = _StubRng(StrikeOutcome.SUCCESS)
    eng = ForgeEngine(rng=rng)
    eng.swords = [
        Blade(weapon_id="longsword", value=25, strikes=0),
        Blade(weapon_id="dagger", value=15, strikes=0),
    ]
    eng.start_blade(0)
    assert eng.blade is not None

    # Raise to Lv 4 via SUCCESS
    for _ in range(4):
        res = eng.strike_blade()
        assert res.outcome == StrikeOutcome.SUCCESS
    assert eng.blade.strikes == 4
    val_at_4 = eng.blade.value
    prev_before_dmg = eng.preview_strike()
    assert prev_before_dmg is not None

    # KEEP leaves blade unchanged
    rng.forced_outcome = StrikeOutcome.KEEP
    res_keep = eng.strike_blade()
    assert res_keep.outcome == StrikeOutcome.KEEP
    assert eng.blade.strikes == 4
    assert eng.blade.value == val_at_4

    # DAMAGED reduces strike level (-1), reduces value by 10%, AND reduces BREAK prob
    rng.forced_outcome = StrikeOutcome.DAMAGED
    res_dmg = eng.strike_blade()
    assert res_dmg.outcome == StrikeOutcome.DAMAGED
    assert eng.blade.strikes == 3
    assert eng.blade.value == int(round(val_at_4 * 0.90))
    prev_after_dmg = eng.preview_strike()
    assert prev_after_dmg is not None
    assert prev_after_dmg.slots[StrikeOutcome.BREAK] == prev_before_dmg.slots[StrikeOutcome.BREAK]
    assert prev_after_dmg.probabilities[StrikeOutcome.BREAK] < prev_before_dmg.probabilities[StrikeOutcome.BREAK]

    # BIG_SUCCESS adds +2 strike levels and double value step
    rng.forced_outcome = StrikeOutcome.BIG_SUCCESS
    res_big = eng.strike_blade()
    assert res_big.outcome == StrikeOutcome.BIG_SUCCESS
    assert eng.blade.strikes == 5

    # BREAK shatters the blade and saves last_broken_blade
    rng.forced_outcome = StrikeOutcome.BREAK
    res_brk = eng.strike_blade()
    assert res_brk.outcome == StrikeOutcome.BREAK
    assert res_brk.shattered is True
    assert eng.blade is None
    assert eng.last_broken_blade is not None
    assert eng.last_broken_blade.strikes == 5


def test_evolutions_at_10_20_30_40_50_and_creative_weapons():
    rng = _StubRng(StrikeOutcome.SUCCESS)
    eng = ForgeEngine(rng=rng)
    eng.swords = [Blade(weapon_id="dagger", value=15, strikes=0)]
    eng.start_blade(0)
    assert eng.blade is not None
    assert eng.blade.name == "Iron Dagger"

    seen: dict[int, str] = {}
    for _ in range(50):
        res = eng.strike_blade()
        assert res.ok and not res.shattered
        if res.evolved_into:
            seen[eng.blade.strikes] = res.evolved_into

    assert seen == {
        10: "Dirk",
        20: "Stiletto",
        30: "Shadowfang",
        40: "Nightrender",
        50: "Void Whisper",
    }
    assert grade_for_strikes(40).name == "Dragonbane"

    # Creative weapons reach their 6th form at Lv 50, and Bent Spoon grants 1.25x Tribute
    for wid, apex in (
        ("branch", "Cosmic Grove"),
        ("nail", "Eclipse of Death"),
        ("shard", "Astral Singularity"),
        ("spoon", "Sovereign's Decree"),
    ):
        eng2 = ForgeEngine(rng=_StubRng(StrikeOutcome.SUCCESS))
        eng2.day = 5
        eng2.swords = [Blade(weapon_id=wid, value=WEAPONS_BY_ID[wid].base_value, strikes=0)]
        eng2.start_blade(0)
        assert eng2.blade is not None
        eng2.blade.strikes = 50
        assert eng2.blade.name == apex
        if wid == "spoon":
            eng2.blade.value = 100
            assert eng2.preview_tribute_value() == 125


def test_repeating_hit_frenzy_rules():
    rng = _StubRng(StrikeOutcome.KEEP)
    eng = ForgeEngine(rng=rng)
    eng.swords = [Blade(weapon_id="longsword", value=25, strikes=0)]
    eng.start_blade(0)
    assert eng.blade is not None

    # Raise to Lv 5 first so DAMAGED has strikes to drop and multipliers are non-zero
    rng.forced_outcome = StrikeOutcome.SUCCESS
    for _ in range(5):
        eng.strike_blade()
    assert eng.blade.frenzy_hits == 5

    # DAMAGED reduces strikes (5 -> 4) AND adds +1 to frenzy_hits (5 -> 6)
    rng.forced_outcome = StrikeOutcome.DAMAGED
    res_dmg = eng.strike_blade()
    assert res_dmg.outcome == StrikeOutcome.DAMAGED
    assert eng.blade.strikes == 4
    assert eng.blade.frenzy_hits == 6

    # Mix KEEP and BIG_SUCCESS to reach 9, then DAMAGED on hit 10 -> triggers 5-hit Frenzy!
    rng.forced_outcome = StrikeOutcome.KEEP
    eng.strike_blade()
    rng.forced_outcome = StrikeOutcome.BIG_SUCCESS
    eng.strike_blade()
    eng.strike_blade()
    assert eng.blade.frenzy_hits == 9
    rng.forced_outcome = StrikeOutcome.DAMAGED
    res_frz = eng.strike_blade()
    assert res_frz.frenzy_triggered is True
    assert eng.blade.frenzy_hits == 0
    assert eng.blade.frenzy_remaining == 5

    # During Frenzy: BREAK is 0%, while DAMAGED, KEEP, SUCCESS, BIG_SUCCESS stay > 0
    prev = eng.preview_strike()
    assert prev is not None
    assert prev.is_frenzy is True
    assert prev.slots[StrikeOutcome.BREAK] == 0
    assert prev.slots[StrikeOutcome.DAMAGED] > 0
    assert prev.slots[StrikeOutcome.KEEP] > 0
    assert prev.slots[StrikeOutcome.SUCCESS] > 0
    assert prev.slots[StrikeOutcome.BIG_SUCCESS] > 0

    # Consume all 5 Frenzy hits, then build 10 more hits -> triggers a 2nd Frenzy on same sword!
    rng.forced_outcome = StrikeOutcome.SUCCESS
    for _ in range(5):
        eng.strike_blade()
    assert eng.blade.frenzy_remaining == 0
    assert eng.blade.frenzy_hits == 0

    for i in range(10):
        res2 = eng.strike_blade()
        if i == 9:
            assert res2.frenzy_triggered is True
        else:
            assert not res2.frenzy_triggered
    assert eng.blade.frenzy_remaining == 5


def test_frenzy_fifth_hit_cannot_break():
    class _BreakIfPossibleRng(random.Random):
        def choices(self, population, weights=None, *, cum_weights=None, k=1):
            if weights is not None:
                for item, w in zip(population, weights):
                    if item == StrikeOutcome.BREAK and w > 0:
                        return [StrikeOutcome.BREAK]
            return [StrikeOutcome.SUCCESS]

    eng = ForgeEngine(rng=_BreakIfPossibleRng(1))
    eng.swords = [Blade(weapon_id="longsword", value=25, strikes=10, frenzy_remaining=5)]
    eng.start_blade(0)
    assert eng.blade is not None

    # All 5 Frenzy hits (including the 5th hit when frenzy_remaining == 1) must have 0% BREAK
    for hit in range(1, 6):
        res = eng.strike_blade()
        assert res.shattered is False, f"Shattered on Frenzy hit {hit}"
        assert eng.blade is not None
        assert eng.blade.frenzy_remaining == 5 - hit

    # 6th hit is outside Frenzy: BREAK weight is now > 0 and shatters the sword
    res6 = eng.strike_blade()
    assert res6.shattered is True
    assert eng.blade is None


def test_unlimited_sword_list_and_auto_store():
    eng = ForgeEngine(rng=_StubRng(StrikeOutcome.SUCCESS))
    eng.day = 5
    eng.money = 100
    eng.swords = []

    # Store 10 swords in integrated list (unlimited storage)
    for _ in range(10):
        eng.swords.append(Blade(weapon_id="branch", value=14, strikes=0))
        assert eng.start_blade(len(eng.swords) - 1).ok
        for _ in range(2):
            eng.strike_blade()
        assert eng.store_blade().ok
        assert eng.blade is None
    assert len(eng.swords) == 10

    # Equip sword 0, forge more, and let end_day() auto-store it back into swords
    assert eng.start_blade(0).ok
    assert len(eng.swords) == 9
    assert eng.blade is not None and eng.blade.strikes == 2
    eng.strike_blade()
    eng.end_day()
    assert eng.blade is None
    assert len(eng.swords) == 10
    assert eng.swords[-1].strikes == 3

    # Advancing day ADDS 3 daily swords directly into the integrated list
    eng.advance_day()
    assert len(eng.swords) == 13


def test_dynamic_tribute_selection_and_unselect():
    eng = ForgeEngine(rng=_StubRng(StrikeOutcome.SUCCESS))
    eng.swords = [
        Blade(weapon_id="longsword", value=40, strikes=3),
        Blade(weapon_id="longsword", value=50, strikes=4),
        Blade(weapon_id="dagger", value=30, strikes=2),
    ]
    assert eng.tribute_today == 0

    # Select sword 0 & sword 1 -> tribute_today == 90
    assert eng.toggle_tribute_at(0).ok
    assert eng.toggle_tribute_at(1).ok
    assert eng.tribute_today == 90

    # Un-select sword 0 -> tribute_today drops to 50
    assert eng.toggle_tribute_at(0).ok
    assert eng.tribute_today == 50

    # Select active blade -> auto-stores it from anvil into swords, and end_day() hands over ONLY selected swords
    eng.start_blade(0)  # longsword ($40)
    assert eng.blade is not None
    assert eng.toggle_tribute_active().ok
    assert eng.blade is None
    assert eng.tribute_today == 90
    rep = eng.end_day()
    assert rep.survived is True
    assert rep.tribute_paid == 90
    assert eng.money == 90
    # Unselected dagger ($30) stays in eng.swords!
    assert len(eng.swords) == 1
    assert eng.swords[0].weapon_id == "dagger"

    # Also verify toggle_tribute_at(0) auto-stores an active anvil blade when selected
    eng.advance_day()
    eng.start_blade(0)
    assert eng.blade is not None
    assert eng.toggle_tribute_at(0).ok
    assert eng.blade is None
    assert eng.swords[-1].selected_for_tribute is True


def test_three_lives_and_gentle_money_curve():
    assert DAILY_QUOTAS[1] == 50
    assert DAILY_QUOTAS[2] == 65
    assert DAILY_QUOTAS[3] == 80
    assert DAILY_QUOTAS[FINALE_DAY] == FINALE_QUOTA == 50000
    assert len(DAILY_QUOTAS) == FINALE_DAY
    # Strictly increasing across all 30 days
    for d in range(1, FINALE_DAY):
        assert DAILY_QUOTAS[d] < DAILY_QUOTAS[d + 1]

    eng = ForgeEngine(rng=_StubRng())
    assert eng.lives == MAX_LIVES == 3

    # Fail Day 1 -> 2 lives left, advances to Day 2
    rep1 = eng.end_day()
    assert rep1.life_lost is True
    assert rep1.lives_remaining == 2
    assert eng.phase == RunPhase.DAY_SUMMARY
    eng.advance_day()
    assert eng.day == 2

    # Fail Day 2 -> 1 life left, advances to Day 3
    rep2 = eng.end_day()
    assert rep2.life_lost is True
    assert rep2.lives_remaining == 1
    assert eng.phase == RunPhase.DAY_SUMMARY
    eng.advance_day()
    assert eng.day == 3

    # Fail Day 3 -> 0 lives left -> GAME_OVER
    rep3 = eng.end_day()
    assert rep3.life_lost is True
    assert rep3.lives_remaining == 0
    assert eng.phase == RunPhase.GAME_OVER


def test_money_and_sword_cost_relic_machine_max_8_and_remove():
    eng = ForgeEngine(rng=_StubRng())
    eng.swords = [
        Blade(weapon_id="longsword", value=25, strikes=0),
        Blade(weapon_id="dagger", value=15, strikes=0),
        Blade(weapon_id="dagger", value=15, strikes=0),
    ]

    # Selecting sword and ending day awards BOTH tribute_paid AND spendable money
    eng.start_blade(0)
    for _ in range(5):
        eng.strike_blade()
    assert eng.blade is not None
    expected_val = eng.blade.value
    eng.toggle_tribute_active()
    assert eng.tribute_today == expected_val
    eng.end_day()
    assert eng.money == expected_val
    eng.advance_day()

    # Feeding a sword gives +1 Relic Sword
    eng.start_blade(0)
    eng.feed_relic_machine()
    assert eng.relic_swords == 1

    # Buy a 1-sword relic
    eng.relic_shop = [RELIC_BY_ID["iron_wedge"], RELIC_BY_ID["lucky_clover"]]
    assert eng.buy_relic(0).ok
    assert eng.relic_swords == 0
    assert len(eng.relics) == 1

    # Cannot exceed MAX_RELICS = 8 until removing one
    eng.relic_swords = 20
    for rid in (
        "steady_tongs",
        "quench_oil",
        "master_blueprint",
        "dragons_greed",
        "blazing_tempo",
        "reinforced_anvil",
        "tempered_steel",
    ):
        eng.add_relic_by_id(rid)
    assert len(eng.relics) == MAX_RELICS
    assert not eng.buy_relic(0).ok
    assert eng.remove_relic(0).ok
    assert len(eng.relics) == 7
    assert eng.buy_relic(0).ok
    assert len(eng.relics) == 8


def test_soul_merchant_every_3_days_all_day_and_items():
    rng = _StubRng(StrikeOutcome.BREAK)
    eng = ForgeEngine(rng=rng)
    eng.money = 500
    assert eng.lives == 3

    # Day 1 & Day 2: Merchant absent
    assert eng.soul_merchant_here is False
    assert eng.next_soul_merchant_day() == 3
    assert not eng.buy_soul_sword(0).ok
    rep1 = eng.end_day()
    assert rep1.soul_merchant_arrived is False

    eng.advance_day()  # Day 2
    assert eng.soul_merchant_here is False
    rep2 = eng.end_day()
    assert rep2.soul_merchant_arrived is True  # Arrives at dawn on Day 3

    eng.advance_day()  # Day 3
    assert eng.soul_merchant_here is True
    eng.lives = 2  # Prepare to test Soul Ember life restore
    assert eng.phase == RunPhase.PLAYING
    assert len(eng.soul_swords) == 2
    assert len(eng.soul_items) == 4

    swords_before = len(eng.swords)
    eng.soul_swords = [(WEAPONS_BY_ID["longsword"], 45)]
    eng.soul_items = [
        SOUL_ITEM_BY_ID["keep_stone"],
        SOUL_ITEM_BY_ID["keen_file"],
        SOUL_ITEM_BY_ID["soul_mender"],
        SOUL_ITEM_BY_ID["soul_ember"],
    ]

    # Buy extra sword mid-day -> immediately added to today's Sword List
    assert eng.buy_soul_sword(0).ok
    assert eng.money == 455
    assert len(eng.swords) == swords_before + 1
    assert eng.swords[-1].weapon_id == "longsword"

    # Buy Keep Stone (+1 KEEP), then Keen File (-1 KEEP), Soul Mender, Soul Ember
    assert eng.buy_soul_item(0).ok
    assert eng.permanent_slot_mods[StrikeOutcome.KEEP] == 1
    assert eng.buy_soul_item(0).ok
    assert eng.permanent_slot_mods[StrikeOutcome.KEEP] == 0
    assert eng.buy_soul_item(0).ok  # Soul Mender -> inventory
    assert eng.buy_soul_item(0).ok  # Soul Ember -> +1 Life
    assert eng.lives == 3

    # Still accessible after forging a sword on the same day (Day 3)!
    eng.start_blade(0)
    assert eng.strike_blade().shattered is True
    assert eng.soul_merchant_here is True
    assert eng.blade is None
    assert eng.last_broken_blade is not None
    assert eng.use_item(0).ok
    assert eng.blade is not None
    assert eng.last_broken_blade is None
    assert len(eng.items) == 0

    # Day 4: Merchant leaves again until Day 6
    eng.end_day()
    eng.advance_day()
    assert eng.day == 4
    assert eng.soul_merchant_here is False
    assert eng.soul_swords == []
    assert eng.soul_items == []


def test_day_30_tribute_betrayal_ambush_and_endless():
    # Day 30 Tribute is cumulative; failing ambush check causes GAME_OVER
    eng_fail = ForgeEngine(rng=_StubRng())
    eng_fail.day = FINALE_DAY
    eng_fail.swords = [
        Blade(weapon_id="runeblade", value=30000, strikes=35, selected_for_tribute=True),
        Blade(weapon_id="runeblade", value=25000, strikes=45, selected_for_tribute=True),
        Blade(weapon_id="dagger", value=40, strikes=10, selected_for_tribute=False),
    ]
    assert eng_fail.is_finale_day is True
    assert eng_fail.tribute_today == 55000
    rep = eng_fail.end_day()
    assert rep.survived is True
    assert rep.dragon_slain is False
    assert eng_fail.phase == RunPhase.DRAGON_AMBUSH
    survived, strongest = eng_fail.resolve_ambush()
    assert survived is False  # Dagger Lv 10 < 20 fails ambush parry
    assert strongest is not None and strongest.strikes == 10
    assert eng_fail.phase == RunPhase.GAME_OVER

    # Holding back a Lv 20+ sword stops Ignis-Vael's lunge -> Boss Battle -> Victory -> Endless
    eng = ForgeEngine(rng=_StubRng())
    eng.day = FINALE_DAY
    eng.swords = [
        Blade(weapon_id="runeblade", value=30000, strikes=35, selected_for_tribute=True),
        Blade(weapon_id="runeblade", value=25000, strikes=45, selected_for_tribute=True),
        Blade(weapon_id="longsword", value=400, strikes=25, selected_for_tribute=False),
    ]
    rep2 = eng.end_day()
    assert rep2.survived is True
    assert eng.phase == RunPhase.DRAGON_AMBUSH
    survived2, strongest2 = eng.resolve_ambush()
    assert survived2 is True
    assert strongest2 is not None and strongest2.strikes == 25
    assert eng.phase == RunPhase.BOSS_BATTLE

    eng.finish_boss_battle(True)
    assert eng.dragon_slain is True
    assert eng.phase == RunPhase.VICTORY

    eng.enter_endless()
    assert eng.endless is True
    assert eng.day == FINALE_DAY + 1
    assert eng.current_quota == quota_for_day(FINALE_DAY + 1)
    assert eng.current_quota > FINALE_QUOTA


def test_installed_swords_armory_stage_exact_passives_and_seen_forms():
    eng = ForgeEngine(rng=_StubRng(StrikeOutcome.SUCCESS))
    assert MAX_INSTALLED_SWORDS == 3

    # Evolving dagger Lv 9 -> 10 unlocks dagger:1 (Dirk, Nimble Grip: -1 Frenzy threshold)
    eng.swords = [
        Blade(weapon_id="dagger", value=30, strikes=9),
        Blade(weapon_id="longsword", value=40, strikes=10),
        Blade(weapon_id="branch", value=30, strikes=10),
        Blade(weapon_id="spoon", value=50, strikes=10),
    ]
    eng.start_blade(0)
    res = eng.strike_blade()
    assert res.evolved_into == "Dirk"
    assert "dagger:1" in eng.seen_forms
    assert eng.store_blade().ok  # Stored back at index -1

    # Stage-0 dagger or stage-2 dagger has no passive; stage-1 Dirk installs!
    assert eng.install_sword(len(eng.swords) - 1).ok  # Dirk (dagger:1 -> -1 frenzy threshold)
    assert eng.frenzy_threshold == 9
    assert eng.install_sword(0).ok  # Bastard Sword (longsword:1 -> +1 SUCCESS slot)
    assert eng.install_sword(0).ok  # Living Branch (branch:1 -> -1 BREAK, +1 KEEP slot)
    assert len(eng.installed_swords) == 3

    # Armory full (3/3): cannot install a 4th sword
    assert not eng.install_sword(0).ok

    # Retrieve Dirk -> Frenzy threshold returns to 10; evolve Dirk to Lv 20 (Stiletto, stage 2)
    # Stage-exact rule: Stiletto loses Stage 1's Nimble Grip passive and cannot reinstall!
    dirk_idx = next(i for i, b in enumerate(eng.swords) if b.weapon_id == "dagger") if False else 0
    assert eng.retrieve_installed_sword(dirk_idx).ok
    assert eng.frenzy_threshold == 10
    assert eng.start_blade(len(eng.swords) - 1).ok
    for _ in range(10):
        eng.strike_blade()
    assert eng.blade is not None and eng.blade.evolution_stage == 2  # Stiletto
    assert "dagger:2" in eng.seen_forms
    assert eng.store_blade().ok
    stiletto_idx = len(eng.swords) - 1
    assert not eng.install_sword(stiletto_idx).ok  # Stage 2 has no passive!


def test_all_35_items_registered_and_new_item_effects():
    assert len(SOUL_ITEMS) == 35
    assert len({item.id for item in SOUL_ITEMS}) == 35

    eng = ForgeEngine(rng=_StubRng(StrikeOutcome.SUCCESS))
    eng.day = 3
    eng.money = 1000
    eng.swords = [Blade(weapon_id="longsword", value=40, strikes=2)]
    eng.start_blade(0)
    assert eng.blade is not None

    # Test BLADE_BUFF items + INSTANT_UTILITY items directly via Soul Shop
    eng.soul_items = [
        SOUL_ITEM_BY_ID["relic_token"],
        SOUL_ITEM_BY_ID["mystery_bundle"],
        SOUL_ITEM_BY_ID["polish_cloth"],
        SOUL_ITEM_BY_ID["frenzy_tonic"],
        SOUL_ITEM_BY_ID["berserk_elixir"],
        SOUL_ITEM_BY_ID["temper_scroll"],
        SOUL_ITEM_BY_ID["mirror_shard"],
    ]
    assert eng.buy_soul_item(0).ok
    assert eng.relic_swords == 1
    assert eng.buy_soul_item(0).ok
    assert len(eng.swords) == 2  # +2 random swords
    for _ in range(5):
        assert eng.buy_soul_item(0).ok
    assert len(eng.items) == 5

    # 0: polish_cloth (+25% $)
    assert eng.use_item(0).ok
    assert eng.blade.value == 50

    # 0: frenzy_tonic (+5 hits)
    assert eng.use_item(0).ok
    assert eng.blade.frenzy_hits == 5

    # 0: berserk_elixir (starts Frenzy)
    assert eng.use_item(0).ok
    assert eng.blade.in_frenzy is True

    # 0: temper_scroll (+1 safe level)
    assert eng.use_item(0).ok
    assert eng.blade.strikes == 3

    # 0: mirror_shard (clones blade unselected)
    eng.blade.selected_for_tribute = True
    assert eng.use_item(0).ok
    assert len(eng.swords) == 3
    assert eng.swords[-1].strikes == 3
    assert eng.swords[-1].selected_for_tribute is False

    # Soul Bell immediately refreshes Soul Merchant shop wares
    eng.soul_items = [SOUL_ITEM_BY_ID["soul_bell"], SOUL_ITEM_BY_ID["relic_chisel"]]
    eng.soul_swords = []
    eng.relic_shop = []
    assert eng.buy_soul_item(1).ok  # Relic Chisel refreshes daily Relic Machine
    assert len(eng.relic_shop) == 3
    assert eng.buy_soul_item(0).ok
    assert len(eng.soul_swords) == 2
    assert len(eng.soul_items) == 4

    # Starlight Scroll, Bounty Tag (+50% Tribute), and Phoenix Vial (persisting next BREAK->KEEP ward)
    eng.swords = [Blade(weapon_id="longsword", value=100, strikes=5)]
    eng.start_blade(0)
    assert eng.blade is not None
    eng.items = [
        SOUL_ITEM_BY_ID["starlight_scroll"],
        SOUL_ITEM_BY_ID["bounty_tag"],
        SOUL_ITEM_BY_ID["phoenix_vial"],
    ]
    res_evo = eng.use_item_by_id("starlight_scroll")
    assert res_evo.ok and eng.blade.strikes == 10 and res_evo.evolved_into == "Bastard Sword"
    base_trib = eng.preview_tribute_value(eng.blade)
    assert eng.use_item_by_id("bounty_tag").ok
    assert eng.blade.blessed_tribute is True
    assert eng.preview_tribute_value(eng.blade) == int(round(base_trib * 1.50))
    assert eng.use_item_by_id("phoenix_vial").ok
    assert eng.blade.phoenix_ward is True
    eng.rng.forced_outcome = StrikeOutcome.BREAK
    res_brk = eng.strike_blade()
    assert not res_brk.shattered and res_brk.outcome == StrikeOutcome.KEEP
    assert eng.blade.phoenix_ward is False
    # At max evolution (Lv 50), Starlight Scroll refuses without consuming
    eng.blade.strikes = 50
    eng.items = [SOUL_ITEM_BY_ID["starlight_scroll"]]
    assert not eng.use_item_by_id("starlight_scroll").ok
    assert len(eng.items) == 1
    eng.items = []
    eng.rng.forced_outcome = StrikeOutcome.SUCCESS

    # Multiple copies of the same item can be held and grouped cleanly
    eng.items.extend([
        SOUL_ITEM_BY_ID["quench_vial"],
        SOUL_ITEM_BY_ID["sun_oil"],
        SOUL_ITEM_BY_ID["quench_vial"],
    ])
    grouped = eng.grouped_items()
    assert [(it.id, cnt) for it, cnt in grouped] == [("quench_vial", 2), ("sun_oil", 1)]
    assert eng.has_active_strike_buff is False
    assert eng.use_item_by_id("quench_vial").ok
    assert eng.has_active_strike_buff is True
    assert [(it.id, cnt) for it, cnt in eng.grouped_items()] == [("sun_oil", 1), ("quench_vial", 1)]

    # Combining multiple next-strike items (Quench Vial + Steady Chalk + Sun Oil) stacks cleanly
    eng.items.append(SOUL_ITEM_BY_ID["steady_chalk"])
    assert eng.use_item_by_id("steady_chalk").ok
    assert eng.use_item_by_id("sun_oil").ok
    combined_slots = eng.compute_effective_slots(eng.blade)
    assert combined_slots[StrikeOutcome.BREAK] == 0
    assert combined_slots[StrikeOutcome.DAMAGED] == 0
    assert combined_slots[StrikeOutcome.KEEP] == 0
    assert combined_slots[StrikeOutcome.BIG_SUCCESS] == BASE_SLOTS[StrikeOutcome.BIG_SUCCESS] + 4
    eng.strike_blade()
    assert eng.has_active_strike_buff is False


def test_day_30_equip_sword_protects_tribute_and_drives_ambush():
    # Cannot equip before Day 30
    eng_early = ForgeEngine(rng=_StubRng())
    eng_early.day = FINALE_DAY - 1
    assert not eng_early.equip_blade_at(0).ok

    # On Day 30, equipping clears Tribute mark and chooses that specific sword for battle
    eng = ForgeEngine(rng=_StubRng())
    eng.day = FINALE_DAY
    trib_a = Blade(weapon_id="runeblade", value=30000, strikes=35, selected_for_tribute=True)
    trib_b = Blade(weapon_id="runeblade", value=25000, strikes=45, selected_for_tribute=True)
    shard_spell = Blade(weapon_id="shard", value=800, strikes=50, selected_for_tribute=True)
    spare_higher = Blade(weapon_id="longsword", value=900, strikes=55, selected_for_tribute=False)
    eng.swords = [trib_a, trib_b, shard_spell, spare_higher]

    # Index 2 is shard_spell (Form 6/6, Lv 50) — lower Lv than spare_higher (55)
    res_eq = eng.equip_blade_at(2)
    assert res_eq.ok
    assert eng.equipped_blade is shard_spell
    assert shard_spell.equipped_for_battle is True
    assert shard_spell.selected_for_tribute is False  # Protected from Tribute automatically!

    # Cannot mark equipped blade for Tribute, install it in Armory, or feed it while on anvil
    assert not eng.toggle_tribute_at(2).ok
    assert not eng.install_sword(2).ok
    eng.start_blade(2)
    assert eng.blade is shard_spell
    assert not eng.toggle_tribute_active().ok
    assert not eng.feed_relic_machine().ok

    # Mirror Scroll clone does NOT duplicate equipped_for_battle
    assert shard_spell.clone().equipped_for_battle is False

    # Ending Day 30 auto-stores equipped anvil blade, tributes trib_a & trib_b, and fights with shard_spell
    rep = eng.end_day()
    assert rep.survived is True
    assert eng.phase == RunPhase.DRAGON_AMBUSH
    assert eng.equipped_blade is shard_spell
    survived, chosen = eng.resolve_ambush()
    assert survived is True
    assert chosen is shard_spell
    assert chosen.strikes == 50 and chosen.weapon_id == "shard"

    # Entering endless clears combat equip state
    eng.finish_boss_battle(True)
    eng.enter_endless()
    assert eng.equipped_blade is None

    # Explicitly equipping a < Lv 20 sword uses THAT sword for ambush check
    eng_weak = ForgeEngine(rng=_StubRng())
    eng_weak.day = FINALE_DAY
    weak_dagger = Blade(weapon_id="dagger", value=40, strikes=10)
    strong_spare = Blade(weapon_id="longsword", value=500, strikes=30)
    eng_weak.swords = [
        Blade(weapon_id="runeblade", value=55000, strikes=40, selected_for_tribute=True),
        weak_dagger,
        strong_spare,
    ]
    assert eng_weak.equip_blade_at(1).ok
    eng_weak.end_day()
    ok_ambush, chosen_weak = eng_weak.resolve_ambush()
    assert ok_ambush is False
    assert chosen_weak is weak_dagger

    # Unequipping falls back cleanly to strongest remaining sword
    eng_fb = ForgeEngine(rng=_StubRng())
    eng_fb.day = FINALE_DAY
    eng_fb.swords = [
        Blade(weapon_id="runeblade", value=55000, strikes=40, selected_for_tribute=True),
        Blade(weapon_id="dagger", value=40, strikes=10),
        Blade(weapon_id="longsword", value=500, strikes=30),
    ]
    assert eng_fb.equip_blade_at(1).ok
    assert eng_fb.unequip_blade().ok
    assert eng_fb.equipped_blade is None
    eng_fb.end_day()
    ok_fb, chosen_fb = eng_fb.resolve_ambush()
    assert ok_fb is True
    assert chosen_fb is not None and chosen_fb.strikes == 30


def test_endless_mode_equip_persistence_and_dragon_confrontation():
    eng = ForgeEngine(rng=_StubRng())
    eng.day = FINALE_DAY
    eng.lives = 1
    eng.finish_boss_battle(True)
    assert eng.dragons_slain == 1
    assert eng.lives == eng.max_lives  # Day 30 victory refreshes HP to full
    eng.enter_endless()
    assert eng.can_equip_blade is True
    assert eng.day == FINALE_DAY + 1

    # Equip stays across Endless Mode advance_day()
    apex = Blade(weapon_id="runeblade", value=2000, strikes=50)
    eng.swords.append(apex)
    assert eng.equip_blade_at(len(eng.swords) - 1).ok
    eng.end_day()
    eng.advance_day()
    assert eng.day == FINALE_DAY + 2
    assert eng.equipped_blade is apex

    # Endless dragon tiers scale, daily bounty is awarded once per day, and victory refreshes HP
    d1_name, d1_hp, d1_mult = eng.next_endless_dragon()
    assert d1_name == "Ashen Wyrm" and d1_hp == 550 and d1_mult > 1.0
    money_before = eng.money
    rs_before = eng.relic_swords
    eng.lives = 1
    win1 = eng.finish_endless_dragon_battle(True, d1_name)
    assert win1.ok
    assert eng.lives == eng.max_lives
    assert "HP refreshed" in win1.message
    assert eng.dragons_slain == 2
    assert eng.money > money_before
    assert eng.relic_swords == rs_before + 1

    # Same-day second victory scales to Tier 2, still refreshes HP without repeating daily bounty
    d2_name, d2_hp, _ = eng.next_endless_dragon()
    assert d2_name == "Cinder Sovereign" and d2_hp == 650
    money_after_first = eng.money
    eng.lives = 2
    win2 = eng.finish_endless_dragon_battle(True, d2_name)
    assert win2.ok
    assert eng.lives == eng.max_lives
    assert eng.dragons_slain == 3
    assert eng.money == money_after_first

    # Defeat in Endless costs 1 life while lives remain, then triggers GAME_OVER at 0
    eng.lives = 2
    loss1 = eng.finish_endless_dragon_battle(False, "Abyssal Drake")
    assert not loss1.ok
    assert eng.lives == 1
    assert eng.phase == RunPhase.PLAYING
    loss2 = eng.finish_endless_dragon_battle(False, "Abyssal Drake")
    assert not loss2.ok
    assert eng.lives == 0
    assert eng.phase == RunPhase.GAME_OVER
