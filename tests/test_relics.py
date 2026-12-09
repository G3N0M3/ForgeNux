"""Unit tests covering all 30 sword-cost relics and slot synergies."""

from __future__ import annotations

import random

from forge.engine.engine import BASE_SLOTS, Blade, ForgeEngine
from forge.engine.items import OUTCOME_ORDER, StrikeOutcome
from forge.engine.relics import RELIC_BY_ID, RELICS, max_relic_cost_for_day, roll_relic_shop


class _SequenceRng(random.Random):
    """Deterministic RNG stub for relic testing."""

    def __init__(
        self,
        outcomes: list[StrikeOutcome] | None = None,
        rand_vals: list[float] | None = None,
    ) -> None:
        super().__init__(0)
        self._outcomes = list(outcomes or [])
        self._rand_vals = list(rand_vals or [])

    def choice(self, seq):
        return seq[0]

    def random(self) -> float:
        if self._rand_vals:
            return self._rand_vals.pop(0)
        return 0.99

    def choices(self, population, weights=None, k=1):
        if list(population) == list(OUTCOME_ORDER) and self._outcomes:
            return [self._outcomes.pop(0)]
        return [population[0] for _ in range(k)]

    def sample(self, population, k, *, counts=None):
        return list(population)[:k]


def test_all_33_relics_registered_with_1_to_4_sword_costs():
    assert len(RELICS) == 33
    assert len({r.id for r in RELICS}) == 33
    for r in RELICS:
        assert r.sword_cost in (1, 2, 3, 4)

    shop_d1 = roll_relic_shop([], random.Random(1), day=1, count=3)
    assert len(shop_d1) == 3
    assert all(r.sword_cost == 1 for r in shop_d1)

    shop_d2 = roll_relic_shop([], random.Random(1), day=2, count=3)
    assert len(shop_d2) == 3
    assert max(r.sword_cost for r in shop_d2) == max_relic_cost_for_day(2) == 2

    shop_d3 = roll_relic_shop([], random.Random(1), day=3, count=3)
    assert len(shop_d3) == 3
    assert max(r.sword_cost for r in shop_d3) == max_relic_cost_for_day(3) == 3

    shop_d5 = roll_relic_shop([], random.Random(1), day=5, count=3)
    assert len(shop_d5) == 3
    assert max(r.sword_cost for r in shop_d5) == max_relic_cost_for_day(5) == 4


def test_slot_and_safety_relics():
    # Quench Oil turns first BREAK into KEEP
    rng = _SequenceRng(outcomes=[StrikeOutcome.BREAK, StrikeOutcome.BREAK])
    eng = ForgeEngine(rng=rng)
    eng.swords = [
        Blade(weapon_id="dagger", value=15, strikes=0),
        Blade(weapon_id="dagger", value=15, strikes=0),
    ]
    eng.add_relic_by_id("quench_oil")
    eng.start_blade(0)
    res1 = eng.strike_blade()
    assert not res1.shattered
    assert res1.outcome == StrikeOutcome.KEEP
    assert eng.quench_used_today is True
    res2 = eng.strike_blade()
    assert res2.shattered is True

    # Lucky Horseshoe rerolls first BREAK per blade
    rng_hs = _SequenceRng(outcomes=[StrikeOutcome.BREAK, StrikeOutcome.SUCCESS])
    eng_hs = ForgeEngine(rng=rng_hs)
    eng_hs.swords = [Blade(weapon_id="longsword", value=25, strikes=0)]
    eng_hs.add_relic_by_id("lucky_horseshoe")
    eng_hs.start_blade(0)
    res_hs = eng_hs.strike_blade()
    assert not res_hs.shattered
    assert res_hs.outcome == StrikeOutcome.SUCCESS
    assert eng_hs.blade is not None and eng_hs.blade.horseshoe_used is True

    # Slot modifiers: iron_wedge, steady_tongs, lucky_clover, reinforced_anvil, dragonscale_tongs, tempered_steel
    eng_s = ForgeEngine(rng=_SequenceRng())
    eng_s.swords = [Blade(weapon_id="longsword", value=25, strikes=0)]
    eng_s.add_relic_by_id("iron_wedge")       # +2 SUC
    eng_s.add_relic_by_id("steady_tongs")     # -1 DMG, +1 SUC
    eng_s.add_relic_by_id("lucky_clover")     # +2 BIG
    eng_s.add_relic_by_id("reinforced_anvil") # -1 BRK, +1 KEP
    eng_s.add_relic_by_id("dragonscale_tongs")# -2 BRK, +2 BIG
    eng_s.add_relic_by_id("tempered_steel")   # 0 BRK at Lv 0-2
    eng_s.start_blade(0)
    slots_lv0 = eng_s.preview_strike().slots
    assert slots_lv0[StrikeOutcome.BREAK] == 0
    assert slots_lv0[StrikeOutcome.DAMAGED] == BASE_SLOTS[StrikeOutcome.DAMAGED] - 1
    assert slots_lv0[StrikeOutcome.KEEP] == BASE_SLOTS[StrikeOutcome.KEEP] + 1
    assert slots_lv0[StrikeOutcome.SUCCESS] == BASE_SLOTS[StrikeOutcome.SUCCESS] + 3
    assert slots_lv0[StrikeOutcome.BIG_SUCCESS] == BASE_SLOTS[StrikeOutcome.BIG_SUCCESS] + 4

    eng_s.blade.strikes = 3
    slots_lv3 = eng_s.preview_strike().slots
    # Pure slots: Base 9 - 1 reinforced_anvil - 2 dragonscale_tongs = 6
    assert slots_lv3[StrikeOutcome.BREAK] == 6


def test_evolution_frenzy_and_economy_relics():
    eng = ForgeEngine(
        rng=_SequenceRng(outcomes=[StrikeOutcome.SUCCESS] * 25, rand_vals=[0.99] * 25)
    )
    for rid in (
        "master_blueprint",
        "spare_ingot",
        "evolution_spark",
        "mithril_flux",
        "blood_forge",
        "overdrive_hammer",
        "blazing_tempo",
        "frenzy_crown",
    ):
        eng.add_relic_by_id(rid)
    eng.day = 5
    eng.swords = []
    eng.advance_day()  # day 6, 4 swords delivered
    assert len(eng.swords) == 4
    eng.swords[0] = Blade(weapon_id="runeblade", value=int(round(35 * 1.25)), strikes=0)
    eng.start_blade(0)
    assert eng.blade is not None
    assert eng.blade.value == int(round(35 * 1.25))  # Master Blueprint
    assert eng.frenzy_threshold == 8
    assert eng.frenzy_strike_count == 7

    for _ in range(8):
        res = eng.strike_blade()
    assert res.frenzy_triggered is True
    assert eng.blade.frenzy_remaining == 7

    for _ in range(6):
        eng.strike_blade()
    last_prev = eng.preview_strike()
    assert last_prev is not None
    eng.strike_blade()
    assert eng.blade.frenzy_remaining == 0
    assert eng.blade.value == last_prev.success_value

    # Echo Anvil procs on < 0.25
    eng_e = ForgeEngine(rng=_SequenceRng(outcomes=[StrikeOutcome.SUCCESS], rand_vals=[0.10]))
    eng_e.add_relic_by_id("echo_anvil")
    eng_e.swords = [Blade(weapon_id="dagger", value=15, strikes=0)]
    eng_e.start_blade(0)
    res_e = eng_e.strike_blade()
    assert res_e.echo_triggered is True
    assert eng_e.blade is not None and eng_e.blade.strikes == 2

    # Dragon's Greed + Blood Tax + Cursed Hammer
    eng_c = ForgeEngine(rng=_SequenceRng())
    eng_c.add_relic_by_id("dragons_greed")
    eng_c.add_relic_by_id("blood_tax")
    eng_c.add_relic_by_id("cursed_hammer")
    eng_c.swords = []
    eng_c.advance_day()
    assert len(eng_c.swords) == 2
    eng_c.swords[0] = Blade(weapon_id="longsword", value=25, strikes=0)
    eng_c.start_blade(0)
    assert eng_c.blade is not None
    assert eng_c.preview_strike().slots[StrikeOutcome.BREAK] == BASE_SLOTS[StrikeOutcome.BREAK] + 2
    eng_c.blade.value = 100
    eng_c.blade.strikes = 20
    assert eng_c.preview_tribute_value() == 250  # 100 * 1.25 * 2.0


def test_new_relics_mechanisms():
    # Coal Shovel (+$5 KEEP), Frost Temper (no $ loss on DMG), Salvage Magnet (50% money on BREAK)
    eng = ForgeEngine(rng=_SequenceRng(outcomes=[StrikeOutcome.KEEP, StrikeOutcome.DAMAGED, StrikeOutcome.BREAK]))
    eng.add_relic_by_id("coal_shovel")
    eng.add_relic_by_id("frost_temper")
    eng.add_relic_by_id("salvage_magnet")
    eng.swords = [Blade(weapon_id="longsword", value=40, strikes=3)]
    eng.start_blade(0)
    assert eng.strike_blade().outcome == StrikeOutcome.KEEP
    assert eng.blade is not None and eng.blade.value == 45
    assert eng.strike_blade().outcome == StrikeOutcome.DAMAGED
    assert eng.blade.strikes == 2
    assert eng.blade.value == 45  # Frost Temper keeps $
    money_before = eng.money
    assert eng.strike_blade().shattered is True
    assert eng.money == money_before + 22  # 45 // 2

    # Apprentice Bellows (+$15 on day clear) + Greed Shackle (+50% Tribute, +1 BRK)
    eng2 = ForgeEngine(rng=_SequenceRng())
    eng2.add_relic_by_id("apprentice_bellows")
    eng2.add_relic_by_id("greed_shackle")
    eng2.swords = [Blade(weapon_id="longsword", value=40, strikes=0, selected_for_tribute=True)]
    assert eng2.preview_tribute_value(eng2.swords[0]) == 60
    start_money = eng2.money
    rep = eng2.end_day()
    assert rep.survived is True
    assert eng2.money == start_money + 60 + 15

    # Phoenix Ash (+2 Lv on creation), Astral Forge (+3 Lv on BIG), Titan's Hearth (+2 Frenzy on BIG)
    eng3 = ForgeEngine(rng=_SequenceRng(outcomes=[StrikeOutcome.BIG_SUCCESS]))
    eng3.add_relic_by_id("phoenix_ash")
    eng3.add_relic_by_id("astral_forge")
    eng3.add_relic_by_id("titans_hearth")
    eng3.swords = []
    eng3.advance_day()
    assert all(b.strikes == 2 for b in eng3.swords)
    eng3.start_blade(0)
    assert eng3.strike_blade().outcome == StrikeOutcome.BIG_SUCCESS
    assert eng3.blade is not None
    assert eng3.blade.strikes == 5  # 2 + 3
    assert eng3.blade.frenzy_hits == 2

    # Relic Recycler (+2 Credits on Lv 10+ feed) + Merchant Signet (20% Soul Shop discount)
    eng4 = ForgeEngine(rng=_SequenceRng())
    eng4.add_relic_by_id("relic_recycler")
    eng4.add_relic_by_id("merchant_signet")
    eng4.swords = [Blade(weapon_id="longsword", value=100, strikes=10)]
    eng4.start_blade(0)
    eng4.feed_relic_machine()
    assert eng4.relic_swords == 2
    assert eng4.merchant_price(100) == 80

    # Tribute Ledger carries surplus Tribute over to tomorrow without double-paying money
    eng5 = ForgeEngine(rng=_SequenceRng())
    eng5.add_relic_by_id("tribute_ledger")
    assert RELIC_BY_ID["tribute_ledger"].sword_cost == 2
    quota_d1 = eng5.current_quota  # 50
    eng5.swords = [Blade(weapon_id="longsword", value=quota_d1 + 250, strikes=5, selected_for_tribute=True)]
    rep = eng5.end_day()
    assert rep.survived is True
    assert rep.tribute_paid == quota_d1 + 250
    money_after_d1 = eng5.money
    assert eng5.pending_carryover == 250

    eng5.advance_day()
    assert eng5.day == 2
    assert eng5.tribute_carryover == 250
    assert eng5.tribute_today == 250
    assert eng5.money == money_after_d1  # No extra cash double-paid
    eng5.swords = []  # Clear Day 2 quota purely with $250 carried over
    rep2 = eng5.end_day()
    assert rep2.survived is True
    assert rep2.tribute_paid == 250
    assert eng5.money == money_after_d1

    # Museum Plaque (+10% strike $ per installed sword) & Reroll Gear (1 free [M] refresh/day)
    eng6 = ForgeEngine(rng=_SequenceRng())
    eng6.add_relic_by_id("museum_plaque")
    eng6.installed_swords = [
        Blade(weapon_id="dagger", value=50, strikes=10),
        Blade(weapon_id="longsword", value=70, strikes=10),
    ]
    base_delta = eng6._compute_step_delta(100, eng6.installed_swords[0].blueprint, is_frenzy=False)
    eng6.relics.clear()
    eng6.installed_swords = []
    plain_delta = eng6._compute_step_delta(100, Blade(weapon_id="dagger", value=50, strikes=10).blueprint, is_frenzy=False)
    assert base_delta == max(4, int(round(plain_delta * 1.20)))  # +20% for 2 installed swords

    eng7 = ForgeEngine(rng=random.Random(3))
    assert not eng7.refresh_relic_shop_free().ok  # No Reroll Gear yet
    eng7.add_relic_by_id("reroll_gear")
    eng7.relic_shop = []
    assert eng7.refresh_relic_shop_free().ok
    assert len(eng7.relic_shop) == 3
    assert eng7.relic_reroll_used_today is True
    assert not eng7.refresh_relic_shop_free().ok  # Only once per day
    eng7.advance_day()
    assert eng7.relic_reroll_used_today is False
    assert eng7.refresh_relic_shop_free().ok
