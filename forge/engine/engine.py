"""Pure deterministic game state and 5-outcome slot forging rules for ForgeNux."""

from __future__ import annotations

import random
from dataclasses import dataclass
from enum import Enum

from forge.engine.combat import (
    AMBUSH_MIN_STRIKES,
    can_survive_ambush,
    compute_combat_stats,
    endless_dragon_profile,
)
from forge.engine.items import (
    OUTCOME_ORDER,
    SOUL_ITEM_BY_ID,
    ItemKind,
    SoulItem,
    StrikeOutcome,
    roll_soul_shop,
)
from forge.engine.relics import RELIC_BY_ID, Relic, roll_relic_shop
from forge.engine.weapons import (
    WEAPONS,
    WEAPONS_BY_ID,
    GradeInfo,
    SwordPassive,
    WeaponBlueprint,
    evolution_stage_for_strikes,
    grade_for_strikes,
    next_evolution_strikes,
    passive_for_form,
    unlocked_weapons,
)

MAX_LIVES = 3
MAX_RELICS = 8
MAX_INSTALLED_SWORDS = 3
FINALE_DAY = 30
FINALE_QUOTA = 50000
BASE_BLANKS_PER_DAY = 3
BASE_FRENZY_THRESHOLD = 10
BASE_FRENZY_STRIKES = 5

# Order: BREAK, DAMAGED, KEEP, SUCCESS, BIG_SUCCESS
BASE_SLOTS: dict[StrikeOutcome, int] = {
    StrikeOutcome.BREAK: 9,
    StrikeOutcome.DAMAGED: 3,
    StrikeOutcome.KEEP: 5,
    StrikeOutcome.SUCCESS: 11,
    StrikeOutcome.BIG_SUCCESS: 2,
}


def _compute_daily_quota(day: int) -> int:
    if day <= 1:
        return 50
    if day == FINALE_DAY:
        return FINALE_QUOTA
    raw = 50.0 * (1.27 ** (day - 1))
    step = 5 if day <= 8 else 10
    return int(round(raw / step) * step)


DAILY_QUOTAS: dict[int, int] = {d: _compute_daily_quota(d) for d in range(1, FINALE_DAY + 1)}


def quota_for_day(day: int) -> int:
    """Return the Dragon $ demand for a day."""
    if day in DAILY_QUOTAS:
        return DAILY_QUOTAS[day]
    if day < 1:
        return DAILY_QUOTAS[1]
    return int(round((50.0 * (1.27 ** (day - 1))) / 10) * 10)


def level_rate_multipliers(
    strikes: int,
    break_rate_mult: float = 1.0,
) -> dict[StrikeOutcome, float]:
    """Return dynamic rate multipliers driven by sword strike level.

    At Lv 0: BREAK and DAMAGED are 0.0 (0% risk).
    At Lv 10 (with break_rate_mult=1.0): all multipliers equal 1.0,
    matching the exact raw slot distribution (9/3/5/11/2).
    """
    lv = max(0, strikes)
    return {
        StrikeOutcome.BREAK: 0.0 if lv == 0 else (lv / 10.0) * break_rate_mult,
        StrikeOutcome.DAMAGED: 0.0 if lv == 0 else min(1.8, 0.30 + 0.07 * lv),
        StrikeOutcome.KEEP: 1.0,
        StrikeOutcome.SUCCESS: max(0.45, 1.30 - 0.03 * lv),
        StrikeOutcome.BIG_SUCCESS: max(0.40, 1.50 - 0.05 * lv),
    }


class RunPhase(str, Enum):
    """Current phase of a ForgeNux run."""

    PLAYING = "PLAYING"
    DAY_SUMMARY = "DAY_SUMMARY"
    SOUL_MERCHANT = "SOUL_MERCHANT"
    DRAGON_AMBUSH = "DRAGON_AMBUSH"
    BOSS_BATTLE = "BOSS_BATTLE"
    VICTORY = "VICTORY"
    GAME_OVER = "GAME_OVER"


@dataclass
class Blade:
    """Sword owned by the smith (either on the anvil or in the Sword List)."""

    weapon_id: str
    value: int
    strikes: int
    frenzy_hits: int = 0
    frenzy_remaining: int = 0
    horseshoe_used: bool = False
    selected_for_tribute: bool = False
    blessed_tribute: bool = False
    phoenix_ward: bool = False
    equipped_for_battle: bool = False

    @property
    def blueprint(self) -> WeaponBlueprint:
        return WEAPONS_BY_ID[self.weapon_id]

    @property
    def evolution_stage(self) -> int:
        return evolution_stage_for_strikes(self.strikes)

    @property
    def name(self) -> str:
        return self.blueprint.evolutions[self.evolution_stage]

    @property
    def grade(self) -> GradeInfo:
        return grade_for_strikes(self.strikes)

    @property
    def in_frenzy(self) -> bool:
        return self.frenzy_remaining > 0

    def clone(self) -> Blade:
        return Blade(
            weapon_id=self.weapon_id,
            value=self.value,
            strikes=self.strikes,
            frenzy_hits=self.frenzy_hits,
            frenzy_remaining=self.frenzy_remaining,
            horseshoe_used=self.horseshoe_used,
            selected_for_tribute=self.selected_for_tribute,
            blessed_tribute=self.blessed_tribute,
            phoenix_ward=self.phoenix_ward,
            equipped_for_battle=False,
        )

    def to_dict(self) -> dict:
        """Serialize blade state to a JSON-compatible dict."""
        return {
            "weapon_id": self.weapon_id,
            "value": self.value,
            "strikes": self.strikes,
            "frenzy_hits": self.frenzy_hits,
            "frenzy_remaining": self.frenzy_remaining,
            "horseshoe_used": self.horseshoe_used,
            "selected_for_tribute": self.selected_for_tribute,
            "blessed_tribute": self.blessed_tribute,
            "phoenix_ward": self.phoenix_ward,
            "equipped_for_battle": self.equipped_for_battle,
        }

    @classmethod
    def from_dict(cls, data: dict) -> Blade:
        """Restore a Blade from serialized dict data."""
        wid = str(data.get("weapon_id", "dagger"))
        if wid not in WEAPONS_BY_ID:
            wid = "dagger"
        return cls(
            weapon_id=wid,
            value=max(1, int(data.get("value", WEAPONS_BY_ID[wid].base_value))),
            strikes=max(0, int(data.get("strikes", 0))),
            frenzy_hits=max(0, int(data.get("frenzy_hits", 0))),
            frenzy_remaining=max(0, int(data.get("frenzy_remaining", 0))),
            horseshoe_used=bool(data.get("horseshoe_used", False)),
            selected_for_tribute=bool(data.get("selected_for_tribute", False)),
            blessed_tribute=bool(data.get("blessed_tribute", False)),
            phoenix_ward=bool(data.get("phoenix_ward", False)),
            equipped_for_battle=bool(data.get("equipped_for_battle", False)),
        )


@dataclass(frozen=True)
class StrikePreview:
    """Exact projected slot counts, probabilities, and value changes for the next strike."""

    slots: dict[StrikeOutcome, int]
    probabilities: dict[StrikeOutcome, float]
    success_value: int
    big_success_value: int
    damaged_value: int
    is_frenzy: bool
    will_evolve_on_success: bool
    will_evolve_on_big: bool
    will_trigger_frenzy_on_success: bool
    next_name: str
    next_grade: GradeInfo


@dataclass(frozen=True)
class ActionResult:
    """Outcome of a single player action."""

    ok: bool
    message: str
    outcome: StrikeOutcome | None = None
    shattered: bool = False
    frenzy_triggered: bool = False
    echo_triggered: bool = False
    evolved_into: str | None = None
    day_ended: bool = False


@dataclass(frozen=True)
class DayReport:
    """Summary generated when a day concludes."""

    day: int
    is_finale: bool
    tribute_paid: int
    quota: int
    survived: bool
    life_lost: bool
    lives_remaining: int
    new_weapons: list[WeaponBlueprint]
    soul_merchant_arrived: bool = False
    dragon_slain: bool = False


class ForgeEngine:
    """Deterministic state machine for a complete ForgeNux run."""

    def __init__(self, rng: random.Random | None = None) -> None:
        self.rng = rng or random.Random()
        self.day: int = 1
        self.endless: bool = False
        self.phase: RunPhase = RunPhase.PLAYING

        self.lives: int = MAX_LIVES
        self.max_lives: int = MAX_LIVES
        self.money: int = 0

        self.relics: list[Relic] = []
        self.relic_swords: int = 0
        self.relic_shop: list[Relic] = []

        self.permanent_slot_mods: dict[StrikeOutcome, int] = {o: 0 for o in OUTCOME_ORDER}
        self.next_strike_slot_mods: dict[StrikeOutcome, int] = {o: 0 for o in OUTCOME_ORDER}
        self.next_strike_zero_outcomes: set[StrikeOutcome] = set()
        self.items: list[SoulItem] = []

        self.swords: list[Blade] = []
        self.installed_swords: list[Blade] = []
        self.seen_forms: set[str] = set()

        self.blade: Blade | None = None
        self.last_broken_blade: Blade | None = None
        self.quench_used_today: bool = False
        self.relic_reroll_used_today: bool = False
        self.tribute_carryover: int = 0
        self.pending_carryover: int = 0

        # Wandering Soul Merchant state (visits every 3 days: Day 3, 6, 9, ...)
        self.soul_swords: list[tuple[WeaponBlueprint, int]] = []
        self.soul_items: list[SoulItem] = []

        # Run-wide stats
        self.swords_forged: int = 0
        self.swords_shattered: int = 0
        self.highest_blade_value: int = 0
        self.total_tribute_paid: int = 0
        self.dragon_slain: bool = False
        self.dragons_slain: int = 0
        self.dragon_bounty_claimed_today: bool = False
        self.last_day_report: DayReport | None = None
        self.log: list[str] = []

        delivered = self._deliver_daily_swords()
        self._refresh_relic_shop()
        self._refresh_soul_merchant()
        names = ", ".join(b.name for b in delivered)
        self._add_log(f"Day 1 swords: {names}.")

    def _add_log(self, entry: str) -> None:
        self.log.append(entry)
        if len(self.log) > 30:
            self.log = self.log[-30:]

    def has_relic(self, relic_id: str) -> bool:
        return any(r.id == relic_id for r in self.relics)

    def add_relic_by_id(self, relic_id: str) -> None:
        """Grant a relic directly (useful for testing)."""
        if not self.has_relic(relic_id) and len(self.relics) < MAX_RELICS:
            relic = RELIC_BY_ID[relic_id]
            self.relics.append(relic)

    @property
    def soul_merchant_here(self) -> bool:
        """Soul Merchant visits all day every 3 days (Days 3, 6, 9, ...)."""
        return self.day % 3 == 0

    def next_soul_merchant_day(self) -> int:
        """Return the current day if merchant is present, else next Day N % 3 == 0."""
        rem = self.day % 3
        return self.day if rem == 0 else self.day + (3 - rem)

    @property
    def is_finale_day(self) -> bool:
        return self.day == FINALE_DAY and not self.endless

    @property
    def current_quota(self) -> int:
        return quota_for_day(self.day)

    @property
    def blanks_left(self) -> int:
        return len(self.swords)

    def all_owned_blades(self) -> list[Blade]:
        """Return active anvil blade (if any) followed by all swords in the list."""
        return ([self.blade] if self.blade is not None else []) + list(self.swords)

    def selected_tribute_blades(self) -> list[Blade]:
        """Return all owned blades currently marked for Dragon Tribute."""
        return [b for b in self.all_owned_blades() if b.selected_for_tribute and not b.equipped_for_battle]

    @property
    def can_equip_blade(self) -> bool:
        """Whether combat-sword equipping is unlocked (Day 30 finale or Endless Mode)."""
        return self.is_finale_day or self.endless

    @property
    def equipped_blade(self) -> Blade | None:
        """Return the blade explicitly equipped for dragon combat, if any."""
        for blade in self.all_owned_blades():
            if blade.equipped_for_battle:
                return blade
        return None

    def equip_blade_at(self, owned_index: int) -> ActionResult:
        """Equip an owned sword for dragon battle and protect it from Tribute."""
        if self.phase != RunPhase.PLAYING:
            return ActionResult(False, "Cannot equip swords right now.")
        if not self.can_equip_blade:
            return ActionResult(False, f"Combat equip unlocks on Day {FINALE_DAY}.")
        blades = self.all_owned_blades()
        if not (0 <= owned_index < len(blades)):
            return ActionResult(False, "Invalid sword selection.")

        target = blades[owned_index]
        for blade in blades:
            blade.equipped_for_battle = False
        target.equipped_for_battle = True
        target.selected_for_tribute = False
        stats = compute_combat_stats(target)
        warn = (
            f" (WARN: < Lv {AMBUSH_MIN_STRIKES} ambush check!)"
            if (self.is_finale_day and target.strikes < AMBUSH_MIN_STRIKES)
            else ""
        )
        msg = (
            f"Equipped {target.name} (Lv {target.strikes}, ATK:{stats.atk} BLK:{stats.blk})!"
            f"{warn}"
        )
        self._add_log(msg)
        return ActionResult(True, msg)

    def unequip_blade(self) -> ActionResult:
        """Unequip the currently equipped Day 30 combat sword."""
        if self.phase != RunPhase.PLAYING:
            return ActionResult(False, "Cannot unequip swords right now.")
        eq = self.equipped_blade
        if eq is None:
            return ActionResult(False, "No sword is currently equipped.")
        eq.equipped_for_battle = False
        msg = f"Unequipped {eq.name}."
        self._add_log(msg)
        return ActionResult(True, msg)

    def _record_seen(self, blade: Blade) -> None:
        self.seen_forms.add(f"{blade.weapon_id}:{blade.evolution_stage}")

    def active_sword_passives(self) -> list[SwordPassive]:
        """Return stage-exact passive effects for all currently installed swords."""
        passives: list[SwordPassive] = []
        for blade in self.installed_swords:
            passive = passive_for_form(blade.weapon_id, blade.evolution_stage)
            if passive is not None:
                passives.append(passive)
        return passives

    def install_sword(self, sword_index: int) -> ActionResult:
        """Install a sword from Sword List into one of the 3 Armory slots."""
        if len(self.installed_swords) >= MAX_INSTALLED_SWORDS:
            return ActionResult(
                False,
                f"Armory full ({MAX_INSTALLED_SWORDS}/{MAX_INSTALLED_SWORDS}). Retrieve a sword first.",
            )
        if not (0 <= sword_index < len(self.swords)):
            return ActionResult(False, "Invalid sword selection.")
        blade = self.swords[sword_index]
        if blade.equipped_for_battle:
            return ActionResult(False, f"Unequip {blade.name} before installing in Armory.")
        passive = passive_for_form(blade.weapon_id, blade.evolution_stage)
        if passive is None:
            return ActionResult(
                False,
                f"{blade.name} (Form {blade.evolution_stage + 1}/6) has no installed passive.",
            )
        if any(
            b.weapon_id == blade.weapon_id and b.evolution_stage == blade.evolution_stage
            for b in self.installed_swords
        ):
            return ActionResult(False, f"{passive.name} is already active in Armory!")

        self.swords.pop(sword_index)
        blade.selected_for_tribute = False
        self.installed_swords.append(blade)
        msg = f"Installed {blade.name}: {passive.name} ({passive.short_desc})."
        self._add_log(msg)
        return ActionResult(True, msg)

    def retrieve_installed_sword(self, slot_index: int) -> ActionResult:
        """Retrieve an installed sword back into your Sword List anytime."""
        if not (0 <= slot_index < len(self.installed_swords)):
            return ActionResult(False, "Invalid Armory slot.")
        blade = self.installed_swords.pop(slot_index)
        self.swords.append(blade)
        msg = f"Retrieved {blade.name} back to Sword List."
        self._add_log(msg)
        return ActionResult(True, msg)

    @property
    def tribute_today(self) -> int:
        """Dynamic $ Tribute value of carried-over surplus plus selected swords."""
        selected = self.selected_tribute_blades()
        return self.tribute_carryover + sum(self.preview_tribute_value(b) for b in selected)

    @property
    def frenzy_threshold(self) -> int:
        base = 8 if self.has_relic("blood_forge") else BASE_FRENZY_THRESHOLD
        delta = sum(p.frenzy_threshold_delta for p in self.active_sword_passives())
        return max(6, base + delta)

    @property
    def frenzy_strike_count(self) -> int:
        base = BASE_FRENZY_STRIKES + (2 if self.has_relic("overdrive_hammer") else 0)
        delta = sum(p.frenzy_strikes_delta for p in self.active_sword_passives())
        return max(1, base + delta)

    def compute_daily_swords(self) -> int:
        count = BASE_BLANKS_PER_DAY
        if self.has_relic("spare_ingot"):
            count += 1
        if self.has_relic("blood_tax"):
            count -= 1
        return max(2, count)

    def _create_blade(self, bp: WeaponBlueprint) -> Blade:
        blade = Blade(
            weapon_id=bp.id,
            value=self._starting_value_for(bp),
            strikes=0,
        )
        if self.has_relic("phoenix_ash"):
            self._apply_positive_levels(blade, levels=2, is_frenzy=False)
        self._record_seen(blade)
        self.highest_blade_value = max(self.highest_blade_value, blade.value)
        return blade

    def merchant_price(self, base_cost: int) -> int:
        """Return effective Soul Merchant price after relic & Armory discounts."""
        discount = 20 if self.has_relic("merchant_signet") else 0
        discount += sum(p.merchant_discount_pct for p in self.active_sword_passives())
        discount = min(50, discount)
        if discount > 0:
            return max(1, int(round(base_cost * (1.0 - discount / 100.0))))
        return base_cost

    def _deliver_daily_swords(self) -> list[Blade]:
        count = self.compute_daily_swords()
        pool = unlocked_weapons(self.day)
        delivered: list[Blade] = [
            self._create_blade(self.rng.choice(pool)) for _ in range(count)
        ]
        self.swords.extend(delivered)
        return delivered

    def _refresh_relic_shop(self) -> None:
        self.relic_shop = roll_relic_shop(
            owned_ids=[r.id for r in self.relics],
            rng=self.rng,
            day=self.day,
            count=3,
        )

    def _refresh_soul_merchant(self) -> None:
        if self.soul_merchant_here:
            self.soul_swords, self.soul_items = roll_soul_shop(self.day, self.rng)
        else:
            self.soul_swords = []
            self.soul_items = []

    def available_weapons(self) -> list[WeaponBlueprint]:
        return unlocked_weapons(self.day)

    def _starting_value_for(self, bp: WeaponBlueprint) -> int:
        base_val = bp.base_value
        if self.has_relic("master_blueprint"):
            base_val = int(round(base_val * 1.25))
        return base_val

    def start_blade(self, sword_index: int) -> ActionResult:
        """Pick a sword from the integrated Sword List onto the anvil."""
        if self.phase != RunPhase.PLAYING:
            return ActionResult(False, "Cannot forge right now.")
        if self.blade is not None:
            return ActionResult(False, "Finish or store your current blade first.")
        if not self.swords:
            return ActionResult(
                False,
                "No swords in your list. Press [E] to end day.",
            )
        if not (0 <= sword_index < len(self.swords)):
            return ActionResult(False, "Invalid sword slot.")

        blade = self.swords.pop(sword_index)
        self.last_broken_blade = None
        self.blade = blade
        self.highest_blade_value = max(self.highest_blade_value, blade.value)
        msg = (
            f"Equipped {blade.name} (Lv {blade.strikes}, ${blade.value}) "
            f"[{len(self.swords)} left in list]."
        )
        self._add_log(msg)
        return ActionResult(True, msg)

    def compute_effective_slots(self, blade: Blade) -> dict[StrikeOutcome, int]:
        """Compute integer slot counts for all 5 outcomes (pure slots, independent of level)."""
        slots = dict(BASE_SLOTS)

        for relic in self.relics:
            for outcome, delta in relic.slot_deltas:
                slots[outcome] += delta

        for passive in self.active_sword_passives():
            for o_name, delta in passive.slot_deltas:
                slots[StrikeOutcome(o_name)] += delta

        for outcome, delta in self.permanent_slot_mods.items():
            slots[outcome] += delta

        for outcome, delta in self.next_strike_slot_mods.items():
            slots[outcome] += delta

        for outcome in OUTCOME_ORDER:
            slots[outcome] = max(0, slots[outcome])

        if blade.in_frenzy:
            slots[StrikeOutcome.BREAK] = 0
        elif self.has_relic("tempered_steel") and blade.strikes < 3:
            slots[StrikeOutcome.BREAK] = 0

        for zero_out in self.next_strike_zero_outcomes:
            slots[zero_out] = 0

        if sum(slots.values()) == 0:
            slots[StrikeOutcome.KEEP] = 1
        return slots

    def compute_effective_weights(self, blade: Blade) -> dict[StrikeOutcome, float]:
        """Multiply each outcome's slots by the blade's dynamic strike-level rate."""
        slots = self.compute_effective_slots(blade)
        mults = level_rate_multipliers(blade.strikes, blade.blueprint.break_rate_mult)
        weights = {o: slots[o] * mults[o] for o in OUTCOME_ORDER}
        if sum(weights.values()) <= 0.0:
            weights[StrikeOutcome.KEEP] = 1.0
        return weights

    def compute_forge_base_slots(self) -> dict[StrikeOutcome, int]:
        """Compute current forge slots with no active sword on the anvil."""
        slots = dict(BASE_SLOTS)
        for relic in self.relics:
            for outcome, delta in relic.slot_deltas:
                slots[outcome] += delta
        for passive in self.active_sword_passives():
            for o_name, delta in passive.slot_deltas:
                slots[StrikeOutcome(o_name)] += delta
        for outcome, delta in self.permanent_slot_mods.items():
            slots[outcome] += delta
        for outcome in OUTCOME_ORDER:
            slots[outcome] = max(0, slots[outcome])
        if sum(slots.values()) == 0:
            slots[StrikeOutcome.KEEP] = 1
        return slots

    def slot_breakdown(self) -> list[tuple[StrikeOutcome, int, float, str]]:
        """Return (outcome, slot_count, prob, source_summary) for all 5 consequences."""
        if self.blade is not None:
            slots = self.compute_effective_slots(self.blade)
            mults = level_rate_multipliers(self.blade.strikes, self.blade.blueprint.break_rate_mult)
            weights = self.compute_effective_weights(self.blade)
            total_w = max(1e-9, sum(weights.values()))
        else:
            slots = self.compute_forge_base_slots()
            mults = {o: 1.0 for o in OUTCOME_ORDER}
            weights = {o: float(slots[o]) for o in OUTCOME_ORDER}
            total_w = max(1.0, sum(weights.values()))

        rows: list[tuple[StrikeOutcome, int, float, str]] = []
        for outcome in OUTCOME_ORDER:
            parts = [f"Base {BASE_SLOTS[outcome]}"]

            relic_delta = sum(
                d for rel in self.relics for o, d in rel.slot_deltas if o == outcome
            )
            if relic_delta != 0:
                parts.append(f"Relic {relic_delta:+d}")

            armory_delta = sum(
                d
                for p in self.active_sword_passives()
                for o_name, d in p.slot_deltas
                if o_name == outcome.value
            )
            if armory_delta != 0:
                parts.append(f"Armory {armory_delta:+d}")

            perm_delta = self.permanent_slot_mods.get(outcome, 0)
            if perm_delta != 0:
                parts.append(f"Soul {perm_delta:+d}")

            if self.blade is not None:
                temp_delta = self.next_strike_slot_mods.get(outcome, 0)
                if temp_delta != 0:
                    parts.append(f"Item {temp_delta:+d}")
                if self.blade.in_frenzy and outcome == StrikeOutcome.BREAK:
                    parts.append("Frenzy=0")
                elif (
                    outcome == StrikeOutcome.BREAK
                    and self.has_relic("tempered_steel")
                    and self.blade.strikes < 3
                ):
                    parts.append("Tempered=0")
                elif outcome in self.next_strike_zero_outcomes:
                    parts.append("Item=0")
                else:
                    parts.append(f"Lv x{mults[outcome]:.2f}")

            count = slots[outcome]
            rows.append((outcome, count, weights[outcome] / total_w, " ".join(parts)))
        return rows

    def _compute_step_delta(self, current_value: int, bp: WeaponBlueprint, is_frenzy: bool) -> int:
        raw_next = int(round(current_value * bp.strike_mult))
        delta = max(4, raw_next - current_value)

        if is_frenzy:
            mult = bp.frenzy_value_mult
            if self.has_relic("blazing_tempo"):
                mult *= 1.20
            frenzy_pct = sum(p.frenzy_value_pct for p in self.active_sword_passives())
            if frenzy_pct > 0:
                mult *= 1.0 + frenzy_pct / 100.0
            delta = max(4, int(round(delta * mult)))
        if self.has_relic("mithril_flux"):
            delta = max(4, int(round(delta * 1.15)))
        if self.has_relic("cursed_hammer"):
            delta = max(4, int(round(delta * 1.60)))
        strike_pct = sum(p.strike_value_pct for p in self.active_sword_passives())
        if self.has_relic("museum_plaque") and self.installed_swords:
            strike_pct += 10 * len(self.installed_swords)
        if strike_pct > 0:
            delta = max(4, int(round(delta * (1.0 + strike_pct / 100.0))))
        return delta

    def _project_positive_hit(
        self,
        blade: Blade,
        levels: int,
        is_frenzy: bool,
    ) -> tuple[int, bool, str]:
        """Simulate `levels` (+1 for SUCCESS, +2 for BIG_SUCCESS) without mutating blade."""
        val = blade.value
        strikes = blade.strikes
        old_stage = blade.evolution_stage
        bp = blade.blueprint

        for _ in range(levels):
            delta = self._compute_step_delta(val, bp, is_frenzy=is_frenzy)
            val += delta
            strikes += 1
            new_stage = evolution_stage_for_strikes(strikes)
            if new_stage > old_stage:
                old_stage = new_stage
                if self.has_relic("evolution_spark"):
                    val = int(round(val * 1.25))

        if is_frenzy and blade.frenzy_remaining == 1 and self.has_relic("frenzy_crown"):
            val = int(round(val * 1.35))
        return val, (evolution_stage_for_strikes(strikes) > blade.evolution_stage), bp.evolutions[old_stage]

    def _compute_damaged_value(self, blade: Blade) -> int:
        if self.has_relic("frost_temper"):
            return blade.value
        base_floor = self._starting_value_for(blade.blueprint)
        return max(base_floor, int(round(blade.value * 0.90)))

    def _advance_frenzy_progress(self, blade: Blade, amount: int) -> bool:
        """Add Hit Frenzy progress to a blade; return True if Frenzy activated."""
        blade.frenzy_hits += amount
        if blade.frenzy_hits >= self.frenzy_threshold:
            blade.frenzy_hits = 0
            blade.frenzy_remaining = self.frenzy_strike_count
            return True
        return False

    def preview_strike(self) -> StrikePreview | None:
        """Return exact projected slot counts, probabilities, and outcomes."""
        if self.blade is None:
            return None
        blade = self.blade
        slots = self.compute_effective_slots(blade)
        weights = self.compute_effective_weights(blade)
        total_w = max(1e-9, sum(weights.values()))
        probs = {o: weights[o] / total_w for o in OUTCOME_ORDER}

        suc_val, evo_suc, next_name = self._project_positive_hit(
            blade, levels=1, is_frenzy=blade.in_frenzy
        )
        big_levels = 3 if self.has_relic("astral_forge") else 2
        big_val, evo_big, _ = self._project_positive_hit(
            blade, levels=big_levels, is_frenzy=blade.in_frenzy
        )
        dmg_val = self._compute_damaged_value(blade)
        will_frenzy = (
            not blade.in_frenzy and (blade.frenzy_hits + 1) >= self.frenzy_threshold
        )

        return StrikePreview(
            slots=slots,
            probabilities=probs,
            success_value=suc_val,
            big_success_value=big_val,
            damaged_value=dmg_val,
            is_frenzy=blade.in_frenzy,
            will_evolve_on_success=evo_suc,
            will_evolve_on_big=evo_big,
            will_trigger_frenzy_on_success=will_frenzy,
            next_name=next_name,
            next_grade=grade_for_strikes(blade.strikes + 1),
        )

    def _clear_next_strike_mods(self) -> None:
        self.next_strike_slot_mods = {o: 0 for o in OUTCOME_ORDER}
        self.next_strike_zero_outcomes = set()

    def _roll_outcome_from_weights(self, weights: dict[StrikeOutcome, float]) -> StrikeOutcome:
        w = [weights[o] for o in OUTCOME_ORDER]
        return self.rng.choices(OUTCOME_ORDER, weights=w, k=1)[0]

    def _apply_positive_levels(
        self,
        blade: Blade,
        levels: int,
        is_frenzy: bool,
    ) -> str | None:
        """Apply +1 or +2 strike levels and return evolved form name if evolved."""
        evolved_into: str | None = None
        bp = blade.blueprint
        for _ in range(levels):
            old_stage = blade.evolution_stage
            delta = self._compute_step_delta(blade.value, bp, is_frenzy=is_frenzy)
            blade.value += delta
            blade.strikes += 1
            if blade.evolution_stage > old_stage:
                evolved_into = blade.name
                self._record_seen(blade)
                if self.has_relic("evolution_spark"):
                    blade.value = int(round(blade.value * 1.25))
            self.highest_blade_value = max(self.highest_blade_value, blade.value)
        return evolved_into

    def strike_blade(self) -> ActionResult:
        """Hammer the active sword on the anvil using weighted 5-outcome slots."""
        if self.phase != RunPhase.PLAYING:
            return ActionResult(False, "Cannot strike right now.")
        preview = self.preview_strike()
        if preview is None or self.blade is None:
            return ActionResult(False, "No active sword on the anvil. Press [N].")

        blade = self.blade
        is_frenzy = preview.is_frenzy
        weights = self.compute_effective_weights(blade)
        outcome = self._roll_outcome_from_weights(weights)
        if is_frenzy:
            blade.frenzy_remaining -= 1
        self._clear_next_strike_mods()

        saved_msg = ""
        if outcome == StrikeOutcome.BREAK:
            if self.has_relic("lucky_horseshoe") and not blade.horseshoe_used:
                blade.horseshoe_used = True
                reroll = self._roll_outcome_from_weights(weights)
                if reroll != StrikeOutcome.BREAK:
                    outcome = reroll
                    saved_msg = " (Lucky Horseshoe reroll!)"

            if outcome == StrikeOutcome.BREAK and blade.phoenix_ward:
                blade.phoenix_ward = False
                outcome = StrikeOutcome.KEEP
                saved_msg = " (Phoenix Vial saved as KEEP!)"

            if outcome == StrikeOutcome.BREAK and self.has_relic("quench_oil") and not self.quench_used_today:
                self.quench_used_today = True
                outcome = StrikeOutcome.KEEP
                saved_msg = " (Quench Oil saved as KEEP!)"

        if outcome == StrikeOutcome.BREAK:
            lost_val = blade.value
            name = blade.name
            self.last_broken_blade = blade.clone()
            self.swords_shattered += 1
            self.blade = None
            salvage_msg = ""
            if self.has_relic("salvage_magnet"):
                salvage = max(1, lost_val // 2)
                self.money += salvage
                salvage_msg = f" Salvaged +${salvage}!"
            msg = f"BREAK! {name} shattered at ${lost_val}!{salvage_msg}"
            self._add_log(msg)
            return ActionResult(True, msg, outcome=StrikeOutcome.BREAK, shattered=True)

        if outcome == StrikeOutcome.DAMAGED:
            blade.strikes = max(0, blade.strikes - 1)
            blade.value = self._compute_damaged_value(blade)
            frenzy_triggered = False
            if not is_frenzy:
                frenzy_triggered = self._advance_frenzy_progress(blade, 1)
            crown_msg = ""
            if is_frenzy and blade.frenzy_remaining == 0 and self.has_relic("frenzy_crown"):
                blade.value = int(round(blade.value * 1.35))
                self.highest_blade_value = max(self.highest_blade_value, blade.value)
                crown_msg = " Frenzy Crown x1.35!"
            msg = f"DAMAGED! {blade.name} -> Lv {blade.strikes}, ${blade.value}.{crown_msg}"
            if frenzy_triggered:
                msg += f" -> FRENZY ({blade.frenzy_remaining} safe)!"
            self._add_log(msg)
            return ActionResult(
                True,
                msg,
                outcome=StrikeOutcome.DAMAGED,
                frenzy_triggered=frenzy_triggered,
            )

        frenzy_triggered = False
        if outcome == StrikeOutcome.KEEP:
            if self.has_relic("coal_shovel"):
                blade.value += 5
                self.highest_blade_value = max(self.highest_blade_value, blade.value)
            if not is_frenzy:
                frenzy_triggered = self._advance_frenzy_progress(blade, 1)
            crown_msg = ""
            if is_frenzy and blade.frenzy_remaining == 0 and self.has_relic("frenzy_crown"):
                blade.value = int(round(blade.value * 1.35))
                self.highest_blade_value = max(self.highest_blade_value, blade.value)
                crown_msg = " Frenzy Crown x1.35!"
            msg = f"KEEP! {blade.name} holds steady at Lv {blade.strikes} (${blade.value}).{saved_msg}{crown_msg}"
            if frenzy_triggered:
                msg += f" -> FRENZY ({blade.frenzy_remaining} safe)!"
            self._add_log(msg)
            return ActionResult(
                True,
                msg,
                outcome=StrikeOutcome.KEEP,
                frenzy_triggered=frenzy_triggered,
            )

        levels = (
            (3 if self.has_relic("astral_forge") else 2)
            if outcome == StrikeOutcome.BIG_SUCCESS
            else 1
        )
        evolved_into = self._apply_positive_levels(blade, levels=levels, is_frenzy=is_frenzy)

        if not is_frenzy:
            frenzy_gain = (
                2
                if (outcome == StrikeOutcome.BIG_SUCCESS and self.has_relic("titans_hearth"))
                else 1
            )
            frenzy_triggered = self._advance_frenzy_progress(blade, frenzy_gain)

        echo_triggered = False
        if (
            not is_frenzy
            and self.has_relic("echo_anvil")
            and self.rng.random() < 0.25
        ):
            echo_triggered = True
            echo_evo = self._apply_positive_levels(blade, levels=1, is_frenzy=False)
            if echo_evo is not None:
                evolved_into = echo_evo
            if not blade.in_frenzy:
                if self._advance_frenzy_progress(blade, 1):
                    frenzy_triggered = True

        crown_msg = ""
        if is_frenzy and blade.frenzy_remaining == 0 and self.has_relic("frenzy_crown"):
            blade.value = int(round(blade.value * 1.35))
            self.highest_blade_value = max(self.highest_blade_value, blade.value)
            crown_msg = " Frenzy Crown x1.35!"

        label = "BIG SUCCESS" if outcome == StrikeOutcome.BIG_SUCCESS else "SUCCESS"
        if is_frenzy:
            label = f"FRENZY {label}"
        msg = f"{label}! {blade.name} Lv {blade.strikes} -> ${blade.value}"
        if evolved_into:
            msg = f"EVOLVED -> {evolved_into}! (Lv {blade.strikes}, ${blade.value})"
        if echo_triggered:
            msg += " [Echo!]"
        if frenzy_triggered:
            msg += f" -> FRENZY ({blade.frenzy_remaining} safe)!"
        msg += saved_msg + crown_msg
        self._add_log(msg)
        return ActionResult(
            True,
            msg,
            outcome=outcome,
            frenzy_triggered=frenzy_triggered,
            echo_triggered=echo_triggered,
            evolved_into=evolved_into,
        )

    def store_blade(self) -> ActionResult:
        """Return the active sword back into the integrated Sword List."""
        if self.phase != RunPhase.PLAYING:
            return ActionResult(False, "Cannot store swords right now.")
        if self.blade is None:
            return ActionResult(False, "No active sword on the anvil to store.")
        blade = self.blade
        self.swords.append(blade)
        self.blade = None
        msg = f"Stored {blade.name} (Lv {blade.strikes}, ${blade.value}) in Sword List."
        self._add_log(msg)
        return ActionResult(True, msg)

    def toggle_tribute_active(self) -> ActionResult:
        """Toggle Tribute selection on the active anvil sword (auto-stores if selected)."""
        if self.blade is None:
            return ActionResult(False, "No active sword on the anvil.")
        blade = self.blade
        if blade.equipped_for_battle:
            return ActionResult(False, f"{blade.name} is equipped for battle! Unequip it first.")
        blade.selected_for_tribute = not blade.selected_for_tribute
        if blade.selected_for_tribute:
            self.swords.append(blade)
            self.blade = None
            msg = f"Selected & stored {blade.name} for Tribute (Total: ${self.tribute_today})."
        else:
            msg = f"Unselected {blade.name} for Tribute (Total: ${self.tribute_today})."
        self._add_log(msg)
        return ActionResult(True, msg)

    def toggle_tribute_at(self, owned_index: int) -> ActionResult:
        """Toggle Tribute selection on any owned sword (auto-stores anvil blade if selected)."""
        blades = self.all_owned_blades()
        if not (0 <= owned_index < len(blades)):
            return ActionResult(False, "Invalid sword selection.")
        blade = blades[owned_index]
        if blade.equipped_for_battle:
            return ActionResult(False, f"{blade.name} is equipped for battle! Unequip it first.")
        blade.selected_for_tribute = not blade.selected_for_tribute
        if blade.selected_for_tribute and blade is self.blade:
            self.swords.append(blade)
            self.blade = None
            msg = f"Selected & stored {blade.name} (${self.preview_tribute_value(blade)}) for Tribute."
        else:
            state = "Selected" if blade.selected_for_tribute else "Unselected"
            msg = f"{state} {blade.name} (${self.preview_tribute_value(blade)}) for Tribute."
        self._add_log(msg)
        return ActionResult(True, msg)

    def preview_tribute_value(self, blade: Blade | None = None) -> int:
        """Return exact $ Dragon Tribute value (also earned as spendable money)."""
        target = blade or self.blade
        if target is None:
            return 0
        val = float(target.value) * target.blueprint.tribute_mult
        if self.has_relic("dragons_greed"):
            val *= 1.25
        if self.has_relic("blood_tax") and target.strikes >= 20:
            val *= 2.0
        if self.has_relic("greed_shackle"):
            val *= 1.50
        if target.blessed_tribute:
            val *= 1.50
        tribute_pct = sum(p.tribute_pct for p in self.active_sword_passives())
        if tribute_pct > 0:
            val *= 1.0 + tribute_pct / 100.0
        return int(round(val))

    def feed_relic_machine(self) -> ActionResult:
        """Feed the active sword into the Relic Machine for +1 Sword Credit."""
        if self.phase != RunPhase.PLAYING:
            return ActionResult(False, "Cannot feed Relic Machine right now.")
        if self.blade is None:
            return ActionResult(False, "No active sword to feed.")

        blade = self.blade
        if blade.equipped_for_battle:
            return ActionResult(False, f"Unequip {blade.name} before feeding Relic Machine.")
        self.swords_forged += 1
        self.highest_blade_value = max(self.highest_blade_value, blade.value)
        credits = 2 if (self.has_relic("relic_recycler") and blade.strikes >= 10) else 1
        self.relic_swords += credits
        self.blade = None
        self.last_broken_blade = None
        msg = f"Fed {blade.name} -> +{credits} Relic Sword (Total: {self.relic_swords})."
        self._add_log(msg)
        return ActionResult(True, msg)

    def buy_relic(self, shop_index: int) -> ActionResult:
        """Purchase a relic from the Relic Machine using Sword Credits (max 8 relics)."""
        if len(self.relics) >= MAX_RELICS:
            return ActionResult(False, f"Relic slots full ({MAX_RELICS}/{MAX_RELICS}). Remove one first.")
        if not (0 <= shop_index < len(self.relic_shop)):
            return ActionResult(False, "Invalid relic choice.")

        relic = self.relic_shop[shop_index]
        if self.relic_swords < relic.sword_cost:
            return ActionResult(
                False,
                f"Need {relic.sword_cost} sword(s) for {relic.name} (have {self.relic_swords}).",
            )

        self.relic_swords -= relic.sword_cost
        self.relics.append(relic)
        self.relic_shop.pop(shop_index)

        if relic.id == "spare_ingot":
            pool = unlocked_weapons(self.day)
            self.swords.append(self._create_blade(self.rng.choice(pool)))

        msg = f"Bought Relic: {relic.name} (-{relic.sword_cost} sword)."
        self._add_log(msg)
        return ActionResult(True, msg)

    def refresh_relic_shop_free(self) -> ActionResult:
        """Refresh the Relic Machine's daily stock once per day via Reroll Gear."""
        if not self.has_relic("reroll_gear"):
            return ActionResult(False, "Requires Reroll Gear relic.")
        if self.relic_reroll_used_today:
            return ActionResult(False, "Reroll Gear already used today.")
        self.relic_reroll_used_today = True
        self._refresh_relic_shop()
        msg = "Reroll Gear refreshed the Relic Machine stock!"
        self._add_log(msg)
        return ActionResult(True, msg)

    def remove_relic(self, relic_index: int) -> ActionResult:
        """Discard an owned relic to free a slot (max 8)."""
        if not (0 <= relic_index < len(self.relics)):
            return ActionResult(False, "Invalid relic index.")
        removed = self.relics.pop(relic_index)
        msg = f"Removed Relic: {removed.name}."
        self._add_log(msg)
        return ActionResult(True, msg)

    @property
    def has_active_strike_buff(self) -> bool:
        """Return True if a next-strike consumable buff is currently primed."""
        return bool(self.next_strike_zero_outcomes) or any(
            delta != 0 for delta in self.next_strike_slot_mods.values()
        )

    def grouped_items(self) -> list[tuple[SoulItem, int]]:
        """Group held inventory items by ID, preserving first-seen order."""
        grouped: dict[str, tuple[SoulItem, int]] = {}
        for item in self.items:
            if item.id in grouped:
                existing, count = grouped[item.id]
                grouped[item.id] = (existing, count + 1)
            else:
                grouped[item.id] = (item, 1)
        return list(grouped.values())

    def use_item_by_id(self, item_id: str) -> ActionResult:
        """Use the first held copy of an item matching `item_id`."""
        for idx, item in enumerate(self.items):
            if item.id == item_id:
                return self.use_item(idx)
        return ActionResult(False, "Item not found in inventory.")

    def use_item(self, item_index: int) -> ActionResult:
        """Activate a consumable Soul Merchant item."""
        if self.phase != RunPhase.PLAYING:
            return ActionResult(False, "Cannot use items right now.")
        if not (0 <= item_index < len(self.items)):
            return ActionResult(False, "Invalid item choice.")

        item = self.items[item_index]
        if item.kind == ItemKind.REVIVE_BLADE:
            if self.blade is not None:
                return ActionResult(False, "Finish or cash out your active sword first.")
            if self.last_broken_blade is None:
                return ActionResult(False, "No broken sword to revive!")
            self.blade = self.last_broken_blade.clone()
            self.last_broken_blade = None
            self.items.pop(item_index)
            msg = f"Soul Mender revived {self.blade.name} (Lv {self.blade.strikes}, ${self.blade.value})!"
            self._add_log(msg)
            return ActionResult(True, msg)

        if item.kind == ItemKind.CONSUMABLE_SLOT:
            if self.blade is None:
                return ActionResult(False, "Put a sword on the anvil first.")
            for outcome, delta in item.slot_deltas:
                self.next_strike_slot_mods[outcome] += delta
            for outcome in item.zero_outcomes:
                self.next_strike_zero_outcomes.add(outcome)
            self.items.pop(item_index)
            msg = f"Used {item.name}: {item.short_desc}."
            self._add_log(msg)
            return ActionResult(True, msg)

        if item.kind == ItemKind.BLADE_BUFF:
            if self.blade is None:
                return ActionResult(False, "Put a sword on the anvil first.")
            res = self._apply_blade_buff(self.blade, item)
            if res.ok:
                self.items.pop(item_index)
                self._add_log(res.message)
            return res

        return ActionResult(False, "Item cannot be used here.")

    def _apply_blade_buff(self, blade: Blade, item: SoulItem) -> ActionResult:
        """Apply an active-blade consumable effect; only return ok if consumed."""
        if item.effect_id == "value_pct":
            blade.value = max(1, int(round(blade.value * (1.0 + item.amount / 100.0))))
            self.highest_blade_value = max(self.highest_blade_value, blade.value)
            return ActionResult(True, f"{item.name}: {blade.name} value -> ${blade.value}!")

        if item.effect_id == "frenzy_hits":
            if blade.in_frenzy:
                return ActionResult(False, "Blade is already in Hit Frenzy!")
            triggered = self._advance_frenzy_progress(blade, item.amount)
            msg = (
                f"{item.name}: {blade.name} enters FRENZY ({blade.frenzy_remaining} safe)!"
                if triggered
                else f"{item.name}: Frenzy progress {blade.frenzy_hits}/{self.frenzy_threshold}."
            )
            return ActionResult(True, msg, frenzy_triggered=triggered)

        if item.effect_id == "start_frenzy":
            if blade.in_frenzy:
                return ActionResult(False, "Blade is already in Hit Frenzy!")
            blade.frenzy_hits = 0
            blade.frenzy_remaining = self.frenzy_strike_count
            return ActionResult(
                True,
                f"{item.name}: {blade.name} enters FRENZY ({blade.frenzy_remaining} safe)!",
                frenzy_triggered=True,
            )

        if item.effect_id == "add_levels":
            evolved = self._apply_positive_levels(blade, levels=item.amount, is_frenzy=blade.in_frenzy)
            msg = (
                f"{item.name}: EVOLVED -> {evolved}! (Lv {blade.strikes}, ${blade.value})"
                if evolved
                else f"{item.name}: {blade.name} Lv {blade.strikes} -> ${blade.value}!"
            )
            return ActionResult(True, msg, evolved_into=evolved)

        if item.effect_id == "clone_blade":
            cloned = blade.clone()
            cloned.selected_for_tribute = False
            self.swords.append(cloned)
            return ActionResult(True, f"{item.name}: Cloned {cloned.name} into Sword List!")

        if item.effect_id == "evolve_next":
            next_lv = next_evolution_strikes(blade.strikes)
            if next_lv is None:
                return ActionResult(False, f"{blade.name} is already at max evolution!")
            evolved = self._apply_positive_levels(
                blade,
                levels=next_lv - blade.strikes,
                is_frenzy=blade.in_frenzy,
            )
            return ActionResult(
                True,
                f"{item.name}: EVOLVED -> {evolved or blade.name}! (Lv {blade.strikes}, ${blade.value})",
                evolved_into=evolved,
            )

        if item.effect_id == "bless_tribute":
            if blade.blessed_tribute:
                return ActionResult(False, f"{blade.name} is already Blessed!")
            blade.blessed_tribute = True
            return ActionResult(True, f"{item.name}: {blade.name} marked Blessed (+50% Tribute $)!")

        if item.effect_id == "phoenix_ward":
            if blade.phoenix_ward:
                return ActionResult(False, f"{blade.name} already has a Phoenix Ward!")
            blade.phoenix_ward = True
            return ActionResult(True, f"{item.name}: {blade.name} warded (next BREAK -> KEEP)!")

        return ActionResult(False, "Unknown blade buff item.")

    def _merchant_arrives_tomorrow(self) -> bool:
        return (self.day + 1) % 3 == 0

    def end_day(self) -> DayReport:
        """Auto-store active sword, hand over selected Tribute swords, and resolve day."""
        if self.blade is not None:
            stored_name = self.blade.name
            self.swords.append(self.blade)
            self.blade = None
            self._add_log(f"Auto-stored {stored_name} in Sword List at dusk.")
        self.last_broken_blade = None

        tributed = [
            b for b in self.swords if b.selected_for_tribute and not b.equipped_for_battle
        ]
        quota = self.current_quota
        is_finale = self.is_finale_day

        if tributed:
            vals = [self.preview_tribute_value(b) for b in tributed]
            money_earned = sum(vals)
            self.swords = [
                b for b in self.swords if not (b.selected_for_tribute and not b.equipped_for_battle)
            ]
            self.money += money_earned
            self.total_tribute_paid += money_earned
            self.swords_forged += len(tributed)
            for b in tributed:
                self.highest_blade_value = max(self.highest_blade_value, b.value)
            self._add_log(
                f"Handed {len(tributed)} sword(s) to Ignis-Vael (+${money_earned})."
            )
        else:
            money_earned = 0

        tribute_paid = self.tribute_carryover + money_earned
        survived = tribute_paid >= quota
        life_lost = False

        if not survived:
            self.pending_carryover = 0
            self.lives = max(0, self.lives - 1)
            life_lost = True
            if self.lives <= 0:
                self.phase = RunPhase.GAME_OVER
                report = DayReport(
                    day=self.day,
                    is_finale=is_finale,
                    tribute_paid=tribute_paid,
                    quota=quota,
                    survived=False,
                    life_lost=True,
                    lives_remaining=0,
                    new_weapons=[],
                    soul_merchant_arrived=False,
                    dragon_slain=False,
                )
                self.last_day_report = report
                self._add_log(f"Day {self.day} failed (${tribute_paid}/${quota}). 0 Lives left!")
                return report

            tomorrow_merchant = self._merchant_arrives_tomorrow()
            new_weapons = [w for w in WEAPONS if w.unlock_day == self.day + 1]
            report = DayReport(
                day=self.day,
                is_finale=is_finale,
                tribute_paid=tribute_paid,
                quota=quota,
                survived=False,
                life_lost=True,
                lives_remaining=self.lives,
                new_weapons=new_weapons,
                soul_merchant_arrived=tomorrow_merchant,
                dragon_slain=False,
            )
            self.last_day_report = report
            self.phase = RunPhase.DAY_SUMMARY
            self._add_log(f"Day {self.day} missed (${tribute_paid}/${quota}). -1 Life ({self.lives}/3)!")
            return report

        if is_finale:
            self.phase = RunPhase.DRAGON_AMBUSH
            report = DayReport(
                day=self.day,
                is_finale=True,
                tribute_paid=tribute_paid,
                quota=quota,
                survived=True,
                life_lost=False,
                lives_remaining=self.lives,
                new_weapons=[],
                soul_merchant_arrived=False,
                dragon_slain=False,
            )
            self.last_day_report = report
            self._add_log(f"Day {FINALE_DAY} tribute paid (${tribute_paid:,}). Ignis-Vael lunges!")
            return report

        tomorrow_merchant = self._merchant_arrives_tomorrow()
        if self.has_relic("apprentice_bellows"):
            self.money += 15
        self.pending_carryover = (
            max(0, tribute_paid - quota) if self.has_relic("tribute_ledger") else 0
        )
        new_weapons = [w for w in WEAPONS if w.unlock_day == self.day + 1]
        report = DayReport(
            day=self.day,
            is_finale=False,
            tribute_paid=tribute_paid,
            quota=quota,
            survived=True,
            life_lost=False,
            lives_remaining=self.lives,
            new_weapons=new_weapons,
            soul_merchant_arrived=tomorrow_merchant,
            dragon_slain=False,
        )
        self.last_day_report = report
        self.phase = RunPhase.DAY_SUMMARY
        self._add_log(f"Day {self.day} cleared (${tribute_paid}/${quota})!")
        return report

    def buy_soul_sword(self, idx: int) -> ActionResult:
        """Buy an extra sword from the Soul Merchant into today's Sword List."""
        if not self.soul_merchant_here:
            return ActionResult(
                False,
                f"Soul Merchant returns on Day {self.next_soul_merchant_day()}.",
            )
        if not (0 <= idx < len(self.soul_swords)):
            return ActionResult(False, "Invalid sword selection.")
        bp, raw_price = self.soul_swords[idx]
        price = self.merchant_price(raw_price)
        if self.money < price:
            return ActionResult(False, f"Need ${price} (have ${self.money}).")
        self.money -= price
        self.soul_swords.pop(idx)
        self.swords.append(self._create_blade(bp))
        msg = f"Bought {bp.name} (-${price}) -> Sword List!"
        self._add_log(msg)
        return ActionResult(True, msg)

    def buy_soul_item(self, idx: int) -> ActionResult:
        """Buy a permanent slot upgrade, consumable, utility, or Soul Ember."""
        if not self.soul_merchant_here:
            return ActionResult(
                False,
                f"Soul Merchant returns on Day {self.next_soul_merchant_day()}.",
            )
        if not (0 <= idx < len(self.soul_items)):
            return ActionResult(False, "Invalid item selection.")
        item = self.soul_items[idx]
        price = self.merchant_price(item.cost)
        if self.money < price:
            return ActionResult(False, f"Need ${price} (have ${self.money}).")

        if item.kind == ItemKind.LIFE_RESTORE:
            if self.lives >= self.max_lives:
                return ActionResult(False, f"Lives already full ({self.lives}/{self.max_lives}).")
            self.money -= price
            self.lives += 1
            self.soul_items.pop(idx)
            msg = f"Soul Ember restored +1 Life ({self.lives}/{self.max_lives})!"
            self._add_log(msg)
            return ActionResult(True, msg)

        self.money -= price
        self.soul_items.pop(idx)
        if item.kind == ItemKind.PERMANENT_SLOT:
            for outcome, delta in item.slot_deltas:
                self.permanent_slot_mods[outcome] += delta
            msg = f"Bought {item.name} (-${price}): {item.short_desc}!"
        elif item.kind == ItemKind.INSTANT_UTILITY:
            if item.effect_id == "relic_swords":
                self.relic_swords += item.amount
                msg = f"Bought {item.name} (-${price}): +{item.amount} Relic Sword(s)!"
            elif item.effect_id == "bonus_swords":
                pool = unlocked_weapons(self.day)
                added = [self._create_blade(self.rng.choice(pool)) for _ in range(item.amount)]
                self.swords.extend(added)
                names = ", ".join(b.name for b in added)
                msg = f"Bought {item.name} (-${price}): +{names}!"
            elif item.effect_id == "refresh_shop":
                self._refresh_soul_merchant()
                msg = f"Rang {item.name} (-${price}): Soul Merchant stock refreshed!"
            elif item.effect_id == "refresh_relics":
                self._refresh_relic_shop()
                msg = f"Used {item.name} (-${price}): Daily Relic Machine stock refreshed!"
            else:
                msg = f"Bought {item.name} (-${price})!"
        else:
            self.items.append(item)
            msg = f"Bought {item.name} (-${price}) -> Inventory!"
        self._add_log(msg)
        return ActionResult(True, msg)

    def advance_day(self) -> list[WeaponBlueprint]:
        """Start the next day and add fresh Dragon swords into the integrated Sword List."""
        self.day += 1
        self.blade = None
        if not self.endless:
            for b in self.swords:
                b.equipped_for_battle = False
        self.dragon_bounty_claimed_today = False
        self.last_broken_blade = None
        self.quench_used_today = False
        self.relic_reroll_used_today = False
        self.tribute_carryover = self.pending_carryover
        self.pending_carryover = 0
        self._clear_next_strike_mods()
        delivered = self._deliver_daily_swords()
        self._refresh_relic_shop()
        self._refresh_soul_merchant()
        self.phase = RunPhase.PLAYING

        newly_unlocked = [w for w in WEAPONS if w.unlock_day == self.day]
        names = ", ".join(b.name for b in delivered)
        if self.is_finale_day:
            self._add_log(f"DAY {FINALE_DAY} FINALE +{names}. Forge 1 >= ${FINALE_QUOTA:,}!")
        else:
            self._add_log(
                f"Day {self.day} +{names}. Demand: ${self.current_quota:,}."
            )
        if self.tribute_carryover > 0:
            self._add_log(f"Tribute Ledger carried over ${self.tribute_carryover:,}!")
        if self.soul_merchant_here:
            self._add_log("Soul Merchant arrived! [W] open all day.")
        return newly_unlocked

    def remaining_combat_swords(self) -> list[Blade]:
        """Return all surviving swords held outside Tribute (anvil, list, Armory)."""
        pool: list[Blade] = []
        if self.blade is not None:
            pool.append(self.blade)
        pool.extend(self.swords)
        pool.extend(self.installed_swords)
        return pool

    def strongest_combat_sword(self) -> Blade | None:
        """Return the highest-level remaining sword available for the Dragon ambush."""
        pool = self.remaining_combat_swords()
        if not pool:
            return None
        return max(pool, key=lambda b: (b.strikes, b.value))

    def combat_blade_for_finale(self) -> Blade | None:
        """Return the explicitly equipped sword if present, else the strongest remaining blade."""
        if self.equipped_blade is not None:
            return self.equipped_blade
        return self.strongest_combat_sword()

    def resolve_ambush(self) -> tuple[bool, Blade | None]:
        """Check whether the smith's combat blade stops Ignis-Vael's lunge."""
        chosen = self.combat_blade_for_finale()
        if can_survive_ambush(chosen):
            self.phase = RunPhase.BOSS_BATTLE
            return True, chosen
        self.phase = RunPhase.GAME_OVER
        self._add_log("Ignis-Vael's ambush shattered your last defense!")
        return False, chosen

    def finish_boss_battle(self, won: bool) -> None:
        """Finalize run outcome after the Day 30 Attack/Block/Spell boss battle."""
        if won:
            self.dragon_slain = True
            self.dragons_slain = max(1, self.dragons_slain + 1)
            old_lives = self.lives
            self.lives = self.max_lives
            self.phase = RunPhase.VICTORY
            hp_note = (
                f" HP refreshed ({self.lives}/{self.max_lives})!"
                if old_lives < self.max_lives
                else ""
            )
            self._add_log(f"IGNIS-VAEL SLAIN! The mountain forge is free!{hp_note}")
        else:
            self.dragon_slain = False
            self.phase = RunPhase.GAME_OVER
            self._add_log("Fell in battle against Ignis-Vael!")

    def next_endless_dragon(self) -> tuple[str, int, float]:
        """Return (name, max_hp, damage_mult) for the next Endless Mode dragon fight."""
        return endless_dragon_profile(max(1, self.dragons_slain))

    def finish_endless_dragon_battle(self, won: bool, dragon_name: str) -> ActionResult:
        """Resolve an optional Endless Mode dragon confrontation without ending a won run."""
        if not self.endless:
            return ActionResult(False, "Endless confrontations unlock after Day 30 victory.")
        if won:
            tier = max(1, self.dragons_slain)
            self.dragons_slain += 1
            old_lives = self.lives
            self.lives = self.max_lives
            hp_note = (
                f" HP refreshed ({self.lives}/{self.max_lives})!"
                if old_lives < self.max_lives
                else f" HP full ({self.lives}/{self.max_lives})!"
            )
            if not self.dragon_bounty_claimed_today:
                self.dragon_bounty_claimed_today = True
                bounty = 500 + 250 * tier
                self.money += bounty
                self.relic_swords += 1
                msg = (
                    f"Slain {dragon_name}! +${bounty:,}, +1 Relic Sword!{hp_note}"
                )
            else:
                msg = f"Slain {dragon_name}! (Slain: {self.dragons_slain}){hp_note}"
            self._add_log(msg)
            return ActionResult(True, msg)

        self.lives = max(0, self.lives - 1)
        if self.lives <= 0:
            self.phase = RunPhase.GAME_OVER
            msg = f"Fell against {dragon_name}! 0 Lives remaining."
        else:
            msg = (
                f"Forced back by {dragon_name}! -1 Life "
                f"({self.lives}/{self.max_lives})."
            )
        self._add_log(msg)
        return ActionResult(False, msg)

    def enter_endless(self) -> list[WeaponBlueprint]:
        """Continue past Day 30 victory into Endless Mode."""
        self.endless = True
        for b in self.all_owned_blades():
            b.equipped_for_battle = False
        return self.advance_day()

    def to_dict(self) -> dict:
        """Serialize complete ForgeEngine run state to a JSON-compatible dict."""
        return {
            "day": self.day,
            "endless": self.endless,
            "phase": self.phase.value,
            "lives": self.lives,
            "max_lives": self.max_lives,
            "money": self.money,
            "relics": [r.id for r in self.relics],
            "relic_swords": self.relic_swords,
            "relic_shop": [r.id for r in self.relic_shop],
            "permanent_slot_mods": {o.value: self.permanent_slot_mods[o] for o in OUTCOME_ORDER},
            "next_strike_slot_mods": {o.value: self.next_strike_slot_mods[o] for o in OUTCOME_ORDER},
            "next_strike_zero_outcomes": sorted(o.value for o in self.next_strike_zero_outcomes),
            "items": [item.id for item in self.items],
            "swords": [b.to_dict() for b in self.swords],
            "installed_swords": [b.to_dict() for b in self.installed_swords],
            "seen_forms": sorted(self.seen_forms),
            "blade": self.blade.to_dict() if self.blade is not None else None,
            "last_broken_blade": (
                self.last_broken_blade.to_dict() if self.last_broken_blade is not None else None
            ),
            "quench_used_today": self.quench_used_today,
            "relic_reroll_used_today": self.relic_reroll_used_today,
            "tribute_carryover": self.tribute_carryover,
            "pending_carryover": self.pending_carryover,
            "soul_swords": [[bp.id, price] for bp, price in self.soul_swords],
            "soul_items": [item.id for item in self.soul_items],
            "swords_forged": self.swords_forged,
            "swords_shattered": self.swords_shattered,
            "highest_blade_value": self.highest_blade_value,
            "total_tribute_paid": self.total_tribute_paid,
            "dragon_slain": self.dragon_slain,
            "dragons_slain": self.dragons_slain,
            "dragon_bounty_claimed_today": self.dragon_bounty_claimed_today,
            "log": list(self.log),
        }

    @classmethod
    def from_dict(cls, data: dict, rng: random.Random | None = None) -> ForgeEngine:
        """Restore a ForgeEngine instance from saved dict data."""
        eng = cls.__new__(cls)
        eng.rng = rng or random.Random()
        eng.day = max(1, int(data.get("day", 1)))
        eng.endless = bool(data.get("endless", False))
        try:
            eng.phase = RunPhase(str(data.get("phase", RunPhase.PLAYING.value)))
        except ValueError:
            eng.phase = RunPhase.PLAYING
        if eng.phase in (RunPhase.DAY_SUMMARY, RunPhase.DRAGON_AMBUSH, RunPhase.BOSS_BATTLE):
            eng.phase = RunPhase.PLAYING

        eng.max_lives = max(1, int(data.get("max_lives", MAX_LIVES)))
        eng.lives = max(0, min(eng.max_lives, int(data.get("lives", MAX_LIVES))))
        eng.money = max(0, int(data.get("money", 0)))

        eng.relics = [
            RELIC_BY_ID[str(rid)]
            for rid in data.get("relics", [])
            if str(rid) in RELIC_BY_ID
        ][:MAX_RELICS]
        eng.relic_swords = max(0, int(data.get("relic_swords", 0)))
        eng.relic_shop = [
            RELIC_BY_ID[str(rid)]
            for rid in data.get("relic_shop", [])
            if str(rid) in RELIC_BY_ID
        ]

        raw_perm = data.get("permanent_slot_mods", {}) or {}
        eng.permanent_slot_mods = {
            o: int(raw_perm.get(o.value, 0)) for o in OUTCOME_ORDER
        }
        raw_next = data.get("next_strike_slot_mods", {}) or {}
        eng.next_strike_slot_mods = {
            o: int(raw_next.get(o.value, 0)) for o in OUTCOME_ORDER
        }
        valid_outcomes = {o.value: o for o in OUTCOME_ORDER}
        eng.next_strike_zero_outcomes = {
            valid_outcomes[str(val)]
            for val in data.get("next_strike_zero_outcomes", [])
            if str(val) in valid_outcomes
        }

        eng.items = [
            SOUL_ITEM_BY_ID[str(iid)]
            for iid in data.get("items", [])
            if str(iid) in SOUL_ITEM_BY_ID
        ]
        eng.swords = [
            Blade.from_dict(b)
            for b in data.get("swords", [])
            if isinstance(b, dict)
        ]
        eng.installed_swords = [
            Blade.from_dict(b)
            for b in data.get("installed_swords", [])
            if isinstance(b, dict)
        ][:MAX_INSTALLED_SWORDS]
        eng.seen_forms = {str(f) for f in data.get("seen_forms", [])}
        for b in eng.swords + eng.installed_swords:
            eng._record_seen(b)
        raw_blade = data.get("blade")
        eng.blade = Blade.from_dict(raw_blade) if isinstance(raw_blade, dict) else None
        if eng.blade is not None:
            eng._record_seen(eng.blade)
        for inst in eng.installed_swords:
            inst.equipped_for_battle = False
        seen_eq = False
        for b in eng.all_owned_blades():
            if b.equipped_for_battle:
                if seen_eq:
                    b.equipped_for_battle = False
                else:
                    b.selected_for_tribute = False
                    seen_eq = True
        raw_broken = data.get("last_broken_blade")
        eng.last_broken_blade = (
            Blade.from_dict(raw_broken) if isinstance(raw_broken, dict) else None
        )
        if eng.last_broken_blade is not None:
            eng.last_broken_blade.equipped_for_battle = False
        eng.quench_used_today = bool(data.get("quench_used_today", False))
        eng.relic_reroll_used_today = bool(data.get("relic_reroll_used_today", False))
        eng.tribute_carryover = max(0, int(data.get("tribute_carryover", 0)))
        eng.pending_carryover = max(0, int(data.get("pending_carryover", 0)))

        eng.soul_swords = []
        for entry in data.get("soul_swords", []):
            if isinstance(entry, (list, tuple)) and len(entry) == 2:
                wid, price = str(entry[0]), int(entry[1])
                if wid in WEAPONS_BY_ID:
                    eng.soul_swords.append((WEAPONS_BY_ID[wid], max(1, price)))

        eng.soul_items = [
            SOUL_ITEM_BY_ID[str(iid)]
            for iid in data.get("soul_items", [])
            if str(iid) in SOUL_ITEM_BY_ID
        ]

        eng.swords_forged = max(0, int(data.get("swords_forged", 0)))
        eng.swords_shattered = max(0, int(data.get("swords_shattered", 0)))
        eng.highest_blade_value = max(0, int(data.get("highest_blade_value", 0)))
        eng.total_tribute_paid = max(0, int(data.get("total_tribute_paid", 0)))
        eng.dragon_slain = bool(data.get("dragon_slain", False))
        default_slain = 1 if eng.dragon_slain else 0
        eng.dragons_slain = max(default_slain, int(data.get("dragons_slain", default_slain)))
        eng.dragon_bounty_claimed_today = bool(data.get("dragon_bounty_claimed_today", False))
        eng.last_day_report = None
        eng.log = [str(entry) for entry in data.get("log", [])][-30:]
        return eng
